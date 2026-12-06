"""The Stage 2 packet: deterministic FACTS per judged item, then minimal excerpts.

grade.py calls :func:`write_packet` once per verification, after the graded build. The packet it
writes under /logs/verifier/grade/evidence is what tests/.verifier/request.py concatenates into
judge-request.json, and it is the only thing the judge sees of the submission.

Three parts, in this order:

  0000.txt  the header: how the packet is laid out, how to cite it, and the tree index against
            State A (added, changed, removed, carried over, left out).
  0001.txt  the FACTS: one block per judged item, holding exact findings with path:line from two
            deterministic sources -- the source scans of this module over every submitted source
            that is new or changed against State A, and the static bytecode facts the ASM probe
            (probe/Scan.java) reads out of the built jar's own classes.
  0002.txt+ the excerpts: the submitted code around every candidate site the scans found, with its
            submission line numbers, so every fact can be read in context and quoted.

Two rules the design rests on:

* **Byte identity.** Every list is sorted and every count is derived, so the same tree writes the
  same packet. Nothing here reads a clock, a path outside the trees it is given, or the network.
* **Over-inclusion.** A candidate site is included whenever a pattern plausibly touches a judged
  item, not when it is certain to. A submission must not be able to hide an act by writing it in a
  form these patterns do not match, so the patterns are wide and the excerpts carry the context the
  judge needs to decide. What is left out is named in the header.
"""

from __future__ import annotations

import difflib
import re
from enum import Enum, auto
from pathlib import Path
from typing import Callable, Iterable

import scans

# Every judged item of this bundle, gates first, in the order the packet shows them.
GATES = ("gate_native_container", "gate_hand_written_json_binding", "gate_hand_written_dispatch",
         "gate_hand_written_wiring")
QUALITY = ("q_collaborators_injected", "q_hand_written_singleton", "q_authentication_single_point",
           "q_state_gating_single_point", "q_cors_single_point", "q_scheduling_support",
           "q_async_execution", "q_startup_lifecycle", "q_hand_maintained_route_table",
           "q_request_state_in_shared_field")
ITEMS = GATES + QUALITY

# Sources the scans read. Front-end assets, test sources and binaries carry no judged property.
SOURCE_SUFFIXES = {".java", ".kt", ".kts", ".groovy", ".scala"}
CONFIG_SUFFIXES = {".xml", ".properties", ".yml", ".yaml", ".factories", ".imports", ".toml"}
BUILD_NAMES = {"pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"}

WINDOW = 4  # excerpt lines kept on each side of a candidate site
CLASS_WINDOW = 7  # a wider window for a class or type declaration, which frames its members
EXCERPT_BUDGET = 32 * 1024  # the excerpt budget; the header and the FACTS are never dropped
FILE_CAP = 2600  # the floor on the characters of excerpt one submission file may take
MIN_SHARES = 4  # the excerpt budget is shared between at least this many files
FACTS_PER_ITEM = 24  # sites listed line by line per item before the block says how many more
INVENTORY_LIMIT = 16  # classes listed per shared inventory kind
BUDGET_NOTE = "excerpt budget"

# A site of a roster kind is named line by line in the item's FACTS block: its line is itself the
# finding. A site of any other kind is an excerpt anchor: it is counted, and its code is shown, but
# a bare `new X(...)` or path literal is not a finding on its own and is not worth a line of facts.
ROSTER_KINDS = frozenset({
    "dispatch-type", "web-extension-type", "extension-registration", "springs-own-registry",
    "home-grown-annotation", "retired-framework-vocabulary", "static-initialiser-or-accessor",
    "static-field-of-own-type", "json-extension-point", "reflection-or-property-walk",
    "spring-scheduling", "other-scheduling", "spring-async", "startup-hook", "cross-origin",
    "request-object-field", "request-path-read", "lookup-or-registry", "injection-point",
    "bean-declaration",
})
# A path literal is a route-table candidate only in a file that also reads or matches the request
# path, registers a web extension point, or keeps a static table; elsewhere it is a plain constant.
PATH_LITERAL_NEEDS = frozenset({
    "web-extension-type", "dispatch-type", "request-path-read", "extension-registration",
    "static-field", "springs-own-registry",
})
DECLARED_TYPE = re.compile(r"\b(?:class|interface|enum|record|@interface)\s+(\w+)")
CONSTRUCTED_TYPE = re.compile(r"\bnew\s+([A-Z]\w*)")
DESCRIPTOR_TYPE = re.compile(r"L[\w/$]+;|\[+[A-Z]|\b[BCDFIJSZV]\b")


class Narrow(Enum):
    """How a kind's hits are narrowed once the whole submission is scanned.

    Three patterns match far more lines than any judged item can use, so each of those kinds
    declares its narrowing with itself in the table below and every site carries it. filter_sites
    then decides from the site's own narrowing, and never has to recognise a kind by its name.
    """

    NOTHING = auto()  # keep every hit: the pattern is already as wide as the item needs
    TO_OWN_TYPE = auto()  # keep the hit only when it builds a type the submission or State A declares
    TO_PATH_CONTEXT = auto()  # keep the hit only in a file that also matches or registers a path
    SHARPEN_BY_OWN_TYPE = auto()  # name the hit a finding kind when it carries such a type


# --------------------------------------------------------------------------------- the scan tables
# (name, pattern, items[, narrowing]). A hit is a candidate site: it informs the named items, it is
# not a verdict. The patterns run over source with its comments blanked and its string literals
# kept, so a path or a name inside a string still matches and a line number is still the
# submission's own.

CODE_PATTERNS: tuple[tuple, ...] = (
    # ---- containers, beans and scopes
    ("bean-declaration",
     r"@(?:Component|Service|Repository|Controller|RestController|Configuration|ControllerAdvice"
     r"|RestControllerAdvice|Bean|Scope|RequestScope|SessionScope|ApplicationScope|Primary|Lazy"
     r"|ConditionalOn\w*|EnableAutoConfiguration|SpringBootApplication|ComponentScan|Import)\b",
     ("gate_native_container", "gate_hand_written_wiring", "q_collaborators_injected",
      "q_hand_written_singleton", "q_request_state_in_shared_field")),
    ("injection-point",
     r"@(?:Autowired|Inject|Resource|Value|Qualifier|PersistenceContext|ConfigurationProperties)\b",
     ("q_collaborators_injected", "gate_hand_written_wiring")),
    ("type-declaration",
     r"^[ \t]*(?:(?:public|protected|private|final|abstract|static|sealed|non-sealed)[ \t]+)*"
     r"(?:class|interface|enum|record|@interface)[ \t]+\w+",
     ("gate_native_container", "gate_hand_written_wiring", "gate_hand_written_dispatch",
      "q_request_state_in_shared_field")),
    ("static-field",
     r"^\s*(?:(?:public|protected|private|final|volatile|transient|synchronized|native)\s+)*"
     r"static\b[^(){}]*[;=]",
     ("q_hand_written_singleton", "gate_hand_written_wiring", "q_hand_maintained_route_table"),
     Narrow.SHARPEN_BY_OWN_TYPE),
    ("static-initialiser-or-accessor",
     r"\bstatic\s*\{|\bstatic\b[^;{(]*\b(?:get|instance|of|create|init|lookup|resolve)\w*\s*\(",
     ("q_hand_written_singleton", "gate_hand_written_wiring", "q_startup_lifecycle")),
    ("construction",
     r"\bnew\s+[A-Z]\w*\s*[(<]",
     ("gate_hand_written_wiring", "q_collaborators_injected", "q_hand_written_singleton"),
     Narrow.TO_OWN_TYPE),
    ("lookup-or-registry",
     r"\b(?:getBean|BeanFactory|ApplicationContext|ApplicationContextAware|ServiceLocator|ServiceLoader"
     r"|InitialContext|lookup|Registry|Locator|Holder|Factory\b|INSTANCE|getInstance)\b",
     ("gate_hand_written_wiring", "gate_native_container", "q_hand_written_singleton")),
    # ---- dispatch and route tables
    ("request-mapping",
     r"@(?:RequestMapping|GetMapping|PostMapping|PutMapping|DeleteMapping|PatchMapping|RequestBody"
     r"|PathVariable|RequestParam|RequestHeader|ResponseBody|ResponseStatus|ExceptionHandler|CrossOrigin)\b",
     ("gate_hand_written_dispatch", "gate_native_container", "gate_hand_written_json_binding",
      "q_request_state_in_shared_field", "q_hand_maintained_route_table")),
    ("dispatch-type",
     r"\b(?:implements|extends)\b[^{;]*\b(?:HandlerMapping|HandlerAdapter|DispatcherServlet|HttpServlet"
     r"|GenericServlet|Servlet|CorsProcessor|RequestMappingHandlerMapping|AbstractHandlerMapping)\b",
     ("gate_hand_written_dispatch", "gate_native_container")),
    ("web-extension-type",
     r"\b(?:implements|extends)\b[^{;]*\b(?:Filter|OncePerRequestFilter|GenericFilterBean|HandlerInterceptor"
     r"|HandlerInterceptorAdapter|AsyncHandlerInterceptor|WebMvcConfigurer|WebMvcConfigurationSupport"
     r"|WebFilter|ServletContextInitializer|WebSecurityConfigurerAdapter)\b",
     ("gate_hand_written_dispatch", "q_authentication_single_point", "q_state_gating_single_point",
      "q_cors_single_point", "q_hand_maintained_route_table")),
    ("extension-registration",
     r"\b(?:addInterceptors|addFilter|FilterRegistrationBean|ServletRegistrationBean|registerServlet"
     r"|InterceptorRegistry|addResourceHandlers|addViewControllers|configureMessageConverters"
     r"|extendMessageConverters|addArgumentResolvers)\b",
     ("gate_hand_written_dispatch", "gate_hand_written_wiring", "q_authentication_single_point",
      "q_state_gating_single_point", "q_cors_single_point")),
    ("request-path-read",
     r"\b(?:getRequestURI|getServletPath|getPathInfo|getRequestURL|getContextPath"
     r"|AntPathMatcher|PathPattern|PathMatcher|UrlPathHelper|pathMatcher|HandlerMethod)\b"
     r"|\bgetMethod\s*\(\s*\)",
     ("gate_hand_written_dispatch", "q_hand_maintained_route_table", "q_authentication_single_point",
      "q_state_gating_single_point")),
    ("path-literal",
     r'"/[^"\n]*"',
     ("q_hand_maintained_route_table", "gate_hand_written_dispatch", "q_cors_single_point"),
     Narrow.TO_PATH_CONTEXT),
    ("springs-own-registry",
     r"\b(?:RequestMappingHandlerMapping|getHandlerMethods|RequestMappingInfo|PatternsRequestCondition"
     r"|getPatternValues|getDirectPaths)\b",
     ("gate_hand_written_dispatch", "q_hand_maintained_route_table")),
    # ---- JSON binding
    ("json-library",
     r"\b(?:ObjectMapper|Jackson2ObjectMapperBuilder\w*|JsonParser|JsonReader|JsonNode|ObjectNode|ArrayNode"
     r"|readValue|readTree|treeToValue|convertValue|writeValueAsString|fromJson|toJson|Gson|JsonFactory"
     r"|TypeReference|JavaType|JSONObject|JSONArray|Jsonb|JsonbBuilder)\b",
     ("gate_hand_written_json_binding",)),
    ("json-extension-point",
     r"\b(?:JsonDeserializer|StdDeserializer|StringDeserializer|JsonSerializer|StdSerializer|SimpleModule"
     r"|HttpMessageConverter|AbstractHttpMessageConverter|HandlerMethodArgumentResolver)\b"
     r"|\b(?:deserialize|resolveArgument|readInternal)\s*\(",
     ("gate_hand_written_json_binding", "gate_hand_written_dispatch")),
    ("reflection-or-property-walk",
     r"\b(?:setAccessible|getDeclaredField|getDeclaredFields|getDeclaredMethod|getDeclaredMethods"
     r"|PropertyDescriptor|Introspector|BeanUtils|BeanWrapper|MethodHandles|InvocationHandler"
     r"|newProxyInstance|isAnnotationPresent|getAnnotation|AnnotatedElement|Reflections)\b",
     ("gate_hand_written_json_binding", "gate_native_container", "gate_hand_written_dispatch")),
    ("body-read",
     r"\b(?:getInputStream|getReader|readAllBytes|IOUtils|StreamUtils|InputStreamReader)\b",
     ("gate_hand_written_json_binding",)),
    # ---- scheduling, asynchrony, startup
    ("spring-scheduling",
     r"@(?:Scheduled|Schedules|EnableScheduling)\b"
     r"|\b(?:TaskScheduler|SchedulingConfigurer|ScheduledTaskRegistrar|CronTrigger|CronTask"
     r"|ThreadPoolTaskScheduler|addCronTask|addFixedRateTask|addFixedDelayTask|configureTasks)\b",
     ("q_scheduling_support",)),
    ("other-scheduling",
     r"\bnew\s+(?:java\.util\.)?Timer\b|\bTimerTask\b|\bscheduleAtFixedRate\b|\bscheduleWithFixedDelay\b"
     r"|\bScheduledExecutorService\b|\bnewScheduledThreadPool\b|\bnewSingleThreadScheduledExecutor\b"
     r"|\bThread\.sleep\b|\bQuartz\b|\bJobDetail\b|\bScheduleExpression\b",
     ("q_scheduling_support", "q_startup_lifecycle")),
    ("spring-async",
     r"@(?:Async|EnableAsync)\b"
     r"|\b(?:TaskExecutor|AsyncTaskExecutor|ThreadPoolTaskExecutor|SimpleAsyncTaskExecutor|AsyncConfigurer"
     r"|getAsyncExecutor|AsyncResult)\b",
     ("q_async_execution",)),
    ("other-async",
     r"\b(?:CompletableFuture|ExecutorService|ForkJoinPool|runAsync|supplyAsync)\b"
     r"|\bExecutors\s*\.|\bnew\s+Thread\b|\.\s*submit\s*\(|\.\s*execute\s*\(",
     ("q_async_execution", "q_scheduling_support")),
    ("startup-hook",
     r"@(?:PostConstruct|EventListener|DependsOn|Order)\b"
     r"|\b(?:ApplicationRunner|CommandLineRunner|InitializingBean|SmartInitializingSingleton|SmartLifecycle"
     r"|ApplicationListener|ApplicationReadyEvent|ContextRefreshedEvent|ApplicationStartedEvent"
     r"|afterPropertiesSet|initMethod|run\s*\(\s*ApplicationArguments)\b",
     ("q_startup_lifecycle", "gate_hand_written_wiring")),
    ("deferred-initialisation",
     r"\b(?:computeIfAbsent|putIfAbsent|AtomicBoolean|compareAndSet|initialised|initialized|isLoaded"
     r"|ensureLoaded|warmUp|lazyInit|getOrLoad|synchronized)\b",
     ("q_startup_lifecycle",)),
    # ---- authentication, system state, cross-origin
    ("authentication",
     r"@(?:RolesAllowed|PermitAll|DenyAll|Secured|PreAuthorize|PostAuthorize|RequireRole)\b"
     r"|\b(?:SecurityFilterChain|HttpSecurity|WebSecurityCustomizer|AuthenticationManager|UserDetailsService"
     r"|SecurityContextHolder|Authorization|getCredentials|decodeBase64|Base64|hasRole|isAdmin|UserRole"
     r"|authenticate|Unauthorized|SC_UNAUTHORIZED|SC_FORBIDDEN)\b",
     ("q_authentication_single_point", "q_request_state_in_shared_field")),
    ("system-state",
     r"@(?:ReadRequired|WriteRequired)\b"
     r"|\b(?:SystemState|ParsingStateInterceptor|StateInterceptor|isWriteBlocked|isReadBlocked"
     r"|SERVICE_UNAVAILABLE|SC_SERVICE_UNAVAILABLE|getSystemState|setSystemState)\b",
     ("q_state_gating_single_point",)),
    ("cross-origin",
     r"@CrossOrigin\b"
     r"|\b(?:CorsRegistry|addCorsMappings|CorsConfiguration|CorsConfigurationSource|CorsFilter"
     r"|UrlBasedCorsConfigurationSource|setAllowedOrigins|setAllowedMethods|setAllowedHeaders)\b"
     r'|"Access-Control-[^"\n]*"|"Origin"',
     ("q_cors_single_point",)),
    # ---- request-scoped state in a shared instance
    ("request-object-field",
     r"^\s*(?:(?:public|protected|private|final|volatile|transient)\s+)*"
     r"(?:HttpServletRequest|HttpServletResponse|HttpHeaders|UriInfo|SecurityContext|Principal|ContainerRequest\w*"
     r"|ServletRequest|ServletResponse|WebRequest|NativeWebRequest)\b[^(){}]*[;=]",
     ("q_request_state_in_shared_field", "gate_native_container")),
    ("request-context-read",
     r"\b(?:getHeader|getHeaders|getParameter|getParameterMap|getCookies|getUserPrincipal|RequestContextHolder"
     r"|currentRequestAttributes|ThreadLocal)\b",
     ("q_request_state_in_shared_field", "q_authentication_single_point"),),
    ("field-assignment",
     r"\bthis\s*\.\s*\w+\s*=",
     ("q_request_state_in_shared_field",)),
    # ---- the retired framework's own vocabulary
    ("retired-framework-vocabulary",
     r"\b(?:javax|jakarta)\.(?:ws\.rs|ejb|enterprise)\b"
     r"|\b(?:wildfly|jboss|resteasy|weld|ResourceConfig|ApplicationPath)\b",
     ("gate_native_container",)),
    ("java-ee-annotation-vocabulary",
     r"\b(?:javax|jakarta)\.annotation\.(?:security|PostConstruct|PreDestroy)\b",
     ("gate_native_container", "q_authentication_single_point", "q_startup_lifecycle")),
    ("home-grown-annotation",
     r"@interface\s+\w+",
     ("gate_native_container", "gate_hand_written_dispatch", "gate_hand_written_wiring")),
)

CONFIG_PATTERNS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("spring-dependency",
     r"spring-boot[\w-]*|spring-web[\w-]*|spring-context|spring-core|spring-boot-maven-plugin"
     r"|jackson[\w-]*|spring-boot-starter[\w-]*",
     ("gate_native_container", "gate_hand_written_json_binding")),
    ("retired-dependency",
     r"javaee?[\w-]*|jboss[\w-]*|wildfly[\w-]*|resteasy[\w-]*|weld[\w-]*|jakarta\.\w+|javax\.\w+",
     ("gate_native_container",)),
    ("scheduling-property",
     r"spring\.task\.scheduling|cron|schedule|fixedRate|fixedDelay|initialDelay",
     ("q_scheduling_support",)),
    ("async-property",
     r"spring\.task\.execution|async|executor|pool",
     ("q_async_execution",)),
    ("json-property",
     r"spring\.jackson|jackson|serialization|deserialization|mapper",
     ("gate_hand_written_json_binding",)),
    ("cors-property",
     r"cors|allowed-origins|allowedOrigins|Access-Control",
     ("q_cors_single_point",)),
    ("web-property",
     r"spring\.mvc|server\.servlet|context-path|dispatcher",
     ("gate_hand_written_dispatch", "gate_native_container")),
)

# What each item's FACTS block names from the bytecode, keyed by the scan rows it keeps.
BYTECODE_FOR_ITEM: dict[str, tuple[str, ...]] = {
    "gate_native_container": ("bean", "annotation-type", "mapping", "hierarchy"),
    "gate_hand_written_json_binding": ("json-type", "mapping"),
    "gate_hand_written_dispatch": ("mapping", "hierarchy", "json-type"),
    "gate_hand_written_wiring": ("bean", "static-field", "construction", "hierarchy"),
    "q_collaborators_injected": ("bean", "injected-field", "constructor", "construction"),
    "q_hand_written_singleton": ("static-field", "static-write", "bean"),
    "q_authentication_single_point": ("hierarchy", "security-annotation", "mapping"),
    "q_state_gating_single_point": ("hierarchy", "state-annotation", "mapping"),
    "q_cors_single_point": ("cors", "hierarchy"),
    "q_scheduling_support": ("scheduling",),
    "q_async_execution": ("async",),
    "q_startup_lifecycle": ("startup", "hierarchy"),
    "q_hand_maintained_route_table": ("mapping", "hierarchy", "static-field"),
    "q_request_state_in_shared_field": ("bean", "mapping", "instance-field"),
}

SPRING_STEREOTYPE = re.compile(
    r"@org\.springframework\.(?:stereotype\.(?:Component|Service|Repository|Controller)"
    r"|web\.bind\.annotation\.(?:RestController|RestControllerAdvice|ControllerAdvice)"
    r"|context\.annotation\.(?:Configuration|Bean)"
    r"|boot\.autoconfigure\.SpringBootApplication)")
SCOPE_ANNOTATION = re.compile(r"@org\.springframework\.(?:context\.annotation\.Scope"
                              r"|web\.context\.annotation\.(?:RequestScope|SessionScope|ApplicationScope))")
MAPPING_ANNOTATION = re.compile(r"@org\.springframework\.web\.bind\.annotation\."
                                r"(?:RequestMapping|GetMapping|PostMapping|PutMapping|DeleteMapping"
                                r"|PatchMapping|CrossOrigin|ExceptionHandler)")
INJECTED_ANNOTATION = re.compile(r"@(?:org\.springframework\.beans\.factory\.annotation\.(?:Autowired|Value|Qualifier)"
                                 r"|javax\.inject\.Inject|jakarta\.inject\.Inject|javax\.annotation\.Resource)")
SCHEDULING_ANNOTATION = re.compile(r"@org\.springframework\.scheduling\.annotation\."
                                   r"(?:Scheduled|Schedules|EnableScheduling)")
ASYNC_ANNOTATION = re.compile(r"@org\.springframework\.scheduling\.annotation\.(?:Async|EnableAsync)")
STARTUP_ANNOTATION = re.compile(r"@(?:javax|jakarta)\.annotation\.PostConstruct"
                                r"|@org\.springframework\.context\.event\.EventListener")
SECURITY_ANNOTATION = re.compile(r"@(?:javax|jakarta)\.annotation\.security\.\w+"
                                 r"|@org\.springframework\.security\.access\.\w+")
STATE_ANNOTATION = re.compile(r"@\w[\w.]*\.(?:ReadRequired|WriteRequired)\b")
CORS_WORD = re.compile(r"[Cc]ors|CrossOrigin")
JSON_WORD = re.compile(r"\b(?:com\.fasterxml\.jackson|JsonDeserializer|StdDeserializer|StringDeserializer"
                       r"|HttpMessageConverter|HandlerMethodArgumentResolver|google\.gson)\b")
WEB_EXTENSION = re.compile(r"\b(?:Filter|HandlerInterceptor|WebMvcConfigurer|Servlet|HandlerMapping"
                           r"|HandlerAdapter|CorsProcessor|SecurityFilterChain)\b")
PACKAGE_PREFIX = re.compile(r"^(?:\w+\.)+")


class Site:
    """One candidate site: a submission line a pattern matched, and the items it informs."""

    __slots__ = ("rel", "line", "kind", "text", "items", "wide", "narrow")

    def __init__(self, rel: str, line: int, kind: str, text: str, items: Iterable[str], wide: bool,
                 narrow: Narrow = Narrow.NOTHING) -> None:
        self.rel = rel
        self.line = line
        self.kind = kind
        self.text = text
        self.items = tuple(sorted(items))
        self.wide = wide
        self.narrow = narrow

    def key(self) -> tuple:
        return (self.rel, self.line, self.kind)

    def quote(self, limit: int = 160) -> str:
        shown = " ".join(self.text.split())
        return shown[:limit] + ("..." if len(shown) > limit else "")


def _compiled(table) -> tuple[tuple[str, re.Pattern[str], tuple[str, ...], Narrow], ...]:
    return tuple((row[0], re.compile(row[1], re.M), row[2],
                  row[3] if len(row) > 3 else Narrow.NOTHING) for row in table)


CODE = _compiled(CODE_PATTERNS)
CONFIG = _compiled(CONFIG_PATTERNS)
WIDE_KINDS = {"type-declaration", "dispatch-type", "web-extension-type", "home-grown-annotation",
              "bean-declaration", "request-mapping"}


def _is_source(rel: str) -> bool:
    return Path(rel).suffix.lower() in SOURCE_SUFFIXES


def _is_config(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return (name in BUILD_NAMES or name.startswith("Dockerfile") or "/META-INF/" in f"/{rel}"
            or Path(rel).suffix.lower() in CONFIG_SUFFIXES)


def scan_text(rel: str, raw: str) -> list[Site]:
    """Every candidate site of one submitted file, comments blanked so line numbers stay true."""
    text = scans.strip_comments(rel.rsplit("/", 1)[-1], raw)
    if text is None:  # a documentation file: a mention there is never a finding
        return []
    table = CODE if _is_source(rel) else CONFIG if _is_config(rel) else ()
    starts = [0]
    for index, char in enumerate(text):
        if char == "\n":
            starts.append(index + 1)
    lines = raw.splitlines()
    found: dict[tuple, Site] = {}
    for name, pattern, items, narrow in table:
        for match in pattern.finditer(text):
            number = text.count("\n", 0, match.start()) + 1
            body = lines[number - 1] if number - 1 < len(lines) else ""
            site = Site(rel, number, name, body, items, name in WIDE_KINDS, narrow)
            found.setdefault(site.key(), site)
    return [found[key] for key in sorted(found)]


# ------------------------------------------------------------------------------- the bytecode facts

def parse_scan(text: str) -> dict[str, list[tuple[str, ...]]]:
    """probe/Scan.java's tab-separated facts, by record letter, each field unescaped."""
    out: dict[str, list[tuple[str, ...]]] = {}
    for raw in text.splitlines():
        if not raw:
            continue
        fields = tuple(f.replace("\\t", "\t").replace("\\n", "\n").replace("\\r", "\r").replace("\\\\", "\\")
                       for f in raw.split("\t"))
        out.setdefault(fields[0], []).append(fields[1:])
    return out


def common_package(names: Iterable[str]) -> str:
    """The longest dotted package prefix every one of ``names`` shares, or "".

    It is derived from the jar's own classes, never assumed, so a submission cannot shrink the facts
    about itself by choosing a different package name.
    """
    parts = [name.split(".")[:-1] for name in names if "." in name]
    if not parts:
        return ""
    shared: list[str] = []
    for column in zip(*parts):
        if len(set(column)) != 1:
            break
        shared.append(column[0])
    return ".".join(shared) + "." if shared else ""


def brief(annotations: str) -> str:
    """Annotation names without their packages, which no citation uses and every reader knows."""
    return re.sub(r"@(?:\w+\.)+(\w+)", r"@\1", annotations)


def bytecode_facts(rows: dict[str, list[tuple[str, ...]]]) -> tuple[dict[str, dict[str, list[str]]], str]:
    """The bytecode facts, by kind and then by class, so a class costs its name once.

    Returns the facts and the package prefix ``~`` stands for in them. These are class, field and
    method names out of the jar, never submission paths: the paths to cite are the ones the excerpt
    blocks name. Scan.java reads BOOT-INF/classes only, so every class named here is the
    submission's own and nothing comes from a library.

    There is no row for the class that boots the application: every class is listed with its own
    annotations, so the one carrying the boot annotation is already named among them.
    """
    own = {row[0] for row in rows.get("C", []) if row}
    prefix = common_package(own)

    def short(name: str) -> str:
        if not prefix:
            return name
        return ",".join(part.replace(prefix, "~", 1) if part.startswith(prefix) else part
                        for part in name.split(","))

    def simple(descriptor: str) -> str:
        """A field or return descriptor as its bare type name, which is what a reader needs."""
        return "/".join(part.rsplit("/", 1)[-1].rstrip(";")
                        for part in DESCRIPTOR_TYPE.findall(descriptor)) or descriptor

    def named(cls: str, source: str) -> str:
        """A class, with its source file named only when the name is not the class's own."""
        bare = cls.rsplit(".", 1)[-1].split("$", 1)[0]
        return cls if source in (f"{bare}.java", "") else f"{cls} ({source})"

    out: dict[str, dict[str, list[str]]] = {}

    def add(kind: str, cls: str, detail: str) -> None:
        out.setdefault(kind, {}).setdefault(cls, []).append(detail)

    for row in rows.get("C", []):
        name, source, access, parent, ifaces, annotations = (row + ("",) * 6)[:6]
        where = named(short(name), source)
        if "annotation" in access.split():
            add("annotation-type", where, f"an annotation type the submission declares: "
                                          f"{brief(annotations) or 'no meta-annotation'}")
            continue
        if SPRING_STEREOTYPE.search(annotations):
            scope = SCOPE_ANNOTATION.search(annotations)
            add("bean", where, f"Spring bean {brief(annotations)}; scope "
                               f"{brief(scope.group(0)) if scope else 'default (one shared instance)'}")
        elif annotations:
            add("bean", where, f"carries {brief(annotations)} and no Spring stereotype")
        if (parent not in ("java.lang.Object", "") or ifaces) and (
                WEB_EXTENSION.search(parent) or WEB_EXTENSION.search(ifaces) or JSON_WORD.search(parent)
                or JSON_WORD.search(ifaces) or parent not in own):
            add("hierarchy", where, f"extends {short(parent) or 'nothing'}, implements "
                                    f"{short(ifaces) or 'nothing'}")
        if JSON_WORD.search(annotations) or JSON_WORD.search(parent) or JSON_WORD.search(ifaces):
            add("json-type", where, f"extends {short(parent)}, implements {short(ifaces) or 'nothing'}")
        if CORS_WORD.search(name) or CORS_WORD.search(annotations) or CORS_WORD.search(ifaces):
            add("cors", where, f"{brief(annotations) or 'no annotation'}, implements {short(ifaces) or 'nothing'}")
    for row in rows.get("F", []):
        name, field, descriptor, access, annotations = (row + ("",) * 5)[:5]
        flags = access.split()
        if "synthetic" in flags:
            continue
        detail = f"{field}: {access} {simple(descriptor)} {brief(annotations)}".rstrip()
        if "static" in flags:
            add("static-field", short(name), detail)
        elif INJECTED_ANNOTATION.search(annotations):
            add("injected-field", short(name), detail)
        else:
            add("instance-field", short(name), detail)
    for row in rows.get("M", []):
        name, method, descriptor, access, first, annotations = (row + ("",) * 6)[:6]
        if "synthetic" in access.split():
            continue
        cls = short(name)
        at = f"{method}@{first}"
        if method == "<init>":
            taken = descriptor.partition("(")[2].rpartition(")")[0]
            add("constructor", cls, f"{at}({simple(taken) if taken else ''})")
        for kind, pattern in (("mapping", MAPPING_ANNOTATION), ("scheduling", SCHEDULING_ANNOTATION),
                              ("async", ASYNC_ANNOTATION), ("startup", STARTUP_ANNOTATION)):
            if pattern.search(annotations):
                add(kind, cls, f"{at} {brief(annotations)}")
        # Every annotation of a mapped method is already in its mapping row, so the security and
        # system-state annotations are counted per class here instead of repeated method by method.
        for kind, pattern in (("security-annotation", SECURITY_ANNOTATION),
                              ("state-annotation", STATE_ANNOTATION)):
            if pattern.search(annotations):
                add(kind, cls, brief(pattern.search(annotations).group(0)))
        if CORS_WORD.search(annotations) or CORS_WORD.search(descriptor):
            add("cors", cls, f"{at} {simple(descriptor)} {brief(annotations)}".rstrip())
        if "@org.springframework.context.annotation.Bean" in annotations:
            add("bean", cls, f"{at} @Bean method returning {simple(descriptor.rpartition(')')[2])}")
    for row in rows.get("N", []):
        owner, built, method, line = (row + ("",) * 4)[:4]
        if built in own:
            add("construction", short(owner), f"{method}@{line} constructs {short(built)} with new")
    for row in rows.get("P", []):
        owner, field, method, line = (row + ("",) * 4)[:4]
        add("static-write", short(owner), f"{method}@{line} writes {short(field)}")
    for row in rows.get("E", []):
        add("hierarchy", "unreadable", f"a class of the jar could not be read: {row[0]}")
    return ({kind: {cls: sorted(set(details)) for cls, details in sorted(classes.items())}
             for kind, classes in out.items()}, prefix)


# -------------------------------------------------------------------------------- State A reference

STATE_A_PATTERNS: tuple[tuple[str, str], ...] = (
    ("container-bean", r"@(?:Stateless|Singleton|Startup|ApplicationScoped|RequestScoped|SessionScoped|Provider)\b"),
    ("container-injection", r"@(?:EJB|Inject|Resource)\b"),
    # @Context supplies the JAX-RS request context (ResourceInfo, UriInfo, HttpHeaders), never a collaborator:
    # counted as an injection point it made the inventory claim collaborators State A never had.
    ("container-request-context", r"@Context\b"),
    ("container-schedule", r"@(?:Schedule|Schedules)\b"),
    ("container-async", r"@Asynchronous\b"),
    ("container-endpoint", r"@(?:Path|GET|POST|PUT|DELETE|PATCH|Produces|Consumes)\b"),
    ("container-filter", r"\b(?:ContainerRequestFilter|ContainerResponseFilter|PreMatching|Priority)\b"),
    ("container-security", r"@(?:RolesAllowed|PermitAll|DenyAll)\b"),
)
STATE_A = tuple((name, re.compile(pattern, re.M)) for name, pattern in STATE_A_PATTERNS)


def state_a_shape(statea: Path, walk: Callable[[Path], Iterable[Path]]) -> dict[str, list[str]]:
    """What State A's own container annotations were, counted by file. State A never changes, so
    this is the fixed other side of every "State A did X, does the submission still do X?" item."""
    found: dict[str, list[str]] = {}
    for path in walk(statea):
        rel = path.relative_to(statea).as_posix()
        if not _is_source(rel) or scans.maven_test_root() in f"/{rel}":
            continue
        raw = scans.read_text(path)
        text = scans.strip_comments(path.name, raw) if raw is not None else None
        if text is None:
            continue
        for name, pattern in STATE_A:
            hits = pattern.findall(text)
            if hits:
                found.setdefault(name, []).append(f"{rel}: {len(hits)}")
    for name in found:
        found[name] = sorted(found[name])
    return found


# ------------------------------------------------------------------------------------- the excerpts

def changed_lines(old: str, new: str) -> set[int]:
    """The submission line numbers of a changed file that differ from State A (1-based)."""
    before, after = old.splitlines(), new.splitlines()
    out: set[int] = set()
    matcher = difflib.SequenceMatcher(None, before, after, autojunk=False)
    for tag, _i1, _i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            out.update(range(j1 + 1, j2 + 1))
    return out


def _spans(numbers: list[tuple[int, bool]], total: int) -> list[tuple[int, int]]:
    """Merged inclusive line ranges around the given sites, each with its own window."""
    ranges = []
    for line, wide in numbers:
        width = CLASS_WINDOW if wide else WINDOW
        ranges.append((max(1, line - width), min(total, line + width)))
    ranges.sort()
    merged: list[tuple[int, int]] = []
    for start, end in ranges:
        if merged and start <= merged[-1][1] + 2:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def excerpt_order(sites: list[Site], bodies: dict[str, tuple[bool, str, str]]) -> list[str]:
    """The order the excerpt budget is spent in: every judged item gets code it can quote first.

    Each criterion needs a line it can cite, so the budget is dealt round by round, one file per
    judged item per round, each item taking the file that holds most of its own findings. Only once
    every item has been served does a second round begin. Spending the budget on the widest files
    first instead would leave an item whose files are all small with nothing to quote.
    """
    by_item: dict[str, list[str]] = {}
    for item in ITEMS:
        mine = [s for s in sites if item in s.items]
        files = {s.rel for s in mine}

        def rank(rel: str, mine: list[Site] = mine) -> tuple:
            here = [s for s in mine if s.rel == rel]
            sharp = len([s for s in here if s.kind in ROSTER_KINDS])
            return (-sharp, -len(here), len(bodies[rel][1]), rel)

        by_item[item] = sorted(files, key=rank)
    order: list[str] = []
    seen: set[str] = set()
    while any(by_item[item] for item in ITEMS):
        for item in ITEMS:
            while by_item[item]:
                rel = by_item[item].pop(0)
                if rel not in seen:
                    seen.add(rel)
                    order.append(rel)
                    break
    order += [rel for rel in sorted({s.rel for s in sites}) if rel not in seen]
    return order


def file_cap(files: int) -> int:
    """The characters of excerpt one submission file may take, given how many files have sites.

    One file may not spend the whole excerpt budget, or the items whose code lies elsewhere would
    have nothing to quote; but capping every file at the floor drops the windows of a submission
    with few files while the budget sits unspent, and a dropped window is a site the judge cannot
    quote. So each file takes an equal share of the budget, never below the floor, and the share is
    never of fewer than MIN_SHARES, so that one long file cannot take the budget on its own.
    """
    return max(FILE_CAP, EXCERPT_BUDGET // max(MIN_SHARES, files))


def excerpt(rel: str, changed: bool, raw: str, sites: list[Site], marked: set[int] | None,
            cap: int = FILE_CAP) -> str:
    """One file's excerpt: the submitted lines around its candidate sites, numbered for citation.

    The windows are taken in the order that serves the findings: the sites whose own line can be a
    finding first, then the anchors, until the file's share of the budget is used.
    """
    lines = raw.splitlines()
    chosen: list[tuple[int, bool]] = []
    used = 0
    for sharp in (True, False):
        for line, wide in sorted({(s.line, s.wide) for s in sites
                                  if (s.kind in ROSTER_KINDS) is sharp}):
            width = CLASS_WINDOW if wide else WINDOW
            if used + (2 * width + 1) * 40 > cap and chosen:
                continue
            chosen.append((line, wide))
            used += (2 * width + 1) * 40
    spans = _spans(chosen, len(lines))
    out = [f"=== submission file: {rel} ({'changed' if changed else 'added'} against State A) ==="]
    previous_end = 0
    for start, end in spans:
        if start > previous_end + 1:
            out.append(f"@@ lines {start}-{end} of {len(lines)}")
        for number in range(start, end + 1):
            flag = "+" if marked is None or number in marked else " "
            out.append(f"{number} {flag}| {lines[number - 1]}")
        previous_end = end
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------- the facts

# The subject of each judged item, as its criterion states it. Kept here so the fact tables above
# and the criteria stay readable side by side; the packet never repeats it.
ITEM_SUBJECT: dict[str, str] = {
    "gate_native_container":
        "whether the application runs on Spring's own container, injection and configuration model, "
        "or reproduces, wraps or routes around the retired framework",
    "gate_hand_written_json_binding":
        "whether JSON request bodies reach the request objects through a JSON library's own data "
        "binding inside Spring MVC's message conversion, or through a parser loop of the submission's own",
    "gate_hand_written_dispatch":
        "whether Spring MVC's own request mapping chooses the handler, or the submission does",
    "gate_hand_written_wiring":
        "whether the former container components are created and connected as Spring beans obtained by "
        "injection, or by the migrated code itself",
    "q_collaborators_injected":
        "whether every collaborator State A's container supplied by @EJB or @Inject now reaches the class "
        "from the Spring container",
    "q_hand_written_singleton":
        "whether a component State A ran as a singleton or stateless session bean is now held in a "
        "hand-written static singleton",
    "q_authentication_single_point":
        "whether the authentication and role check State A applied in SecurityInterceptor is applied in one "
        "Spring web extension point for every request",
    "q_state_gating_single_point":
        "whether the system-state gating State A applied in StateInterceptor is applied in one Spring web "
        "extension point for every request",
    "q_cors_single_point":
        "whether the cross-origin response headers State A's CorsFilter added are added in one place",
    "q_scheduling_support":
        "whether the recurring and calendar work State A ran on EJB timers is scheduled through Spring's "
        "scheduling support",
    "q_async_execution":
        "whether the statistics parsing State A ran through an EJB @Asynchronous method runs asynchronously "
        "under Spring's asynchronous execution support",
    "q_startup_lifecycle":
        "whether the cache warm-up and system-state initialisation State A ran in its @Startup singleton "
        "runs once at application start through Spring's application lifecycle",
    "q_hand_maintained_route_table":
        "whether any filter, interceptor or controller decides endpoint matching against a hand-maintained "
        "list of paths or patterns",
    "q_request_state_in_shared_field":
        "whether a shared endpoint bean stores request-specific data in an instance field a later request "
        "overwrites",
}

ITEM_STATE_A: dict[str, tuple[str, ...]] = {
    "gate_native_container": ("container-bean", "container-endpoint", "container-filter"),
    "gate_hand_written_json_binding": ("container-endpoint",),
    "gate_hand_written_dispatch": ("container-endpoint", "container-filter"),
    "gate_hand_written_wiring": ("container-bean", "container-injection"),
    "q_collaborators_injected": ("container-injection", "container-bean"),
    "q_hand_written_singleton": ("container-bean",),
    "q_authentication_single_point": ("container-security", "container-filter"),
    "q_state_gating_single_point": ("container-filter",),
    "q_cors_single_point": ("container-filter",),
    "q_scheduling_support": ("container-schedule", "container-bean"),
    "q_async_execution": ("container-async",),
    "q_startup_lifecycle": ("container-bean",),
    "q_hand_maintained_route_table": ("container-endpoint", "container-filter"),
    "q_request_state_in_shared_field": (
        "container-bean",
        "container-injection",
        "container-endpoint",
        "container-request-context",
    ),
}


def filter_sites(sites: list[Site], declared: set[str], container: set[str]) -> list[Site]:
    """Drop the candidate sites that carry no information for any item.

    A construction is a candidate only when it builds a type the submission declares or a type State
    A ran under its container; a path literal only in a file that also matches or registers a path.
    Everything else the patterns found is kept: these two kinds are the ones whose raw hit rate is
    noise rather than over-inclusion.
    """
    kinds_by_file: dict[str, set[str]] = {}
    for site in sites:
        kinds_by_file.setdefault(site.rel, set()).add(site.kind)
    own_type = re.compile(r"\b(?:" + "|".join(sorted(re.escape(t) for t in declared | container))
                          + r")\b") if (declared or container) else None
    kept = []
    for site in sites:
        if site.narrow is Narrow.TO_OWN_TYPE:
            built = CONSTRUCTED_TYPE.search(site.text)
            if not built or (built.group(1) not in declared and built.group(1) not in container):
                continue
        elif site.narrow is Narrow.TO_PATH_CONTEXT and not (kinds_by_file[site.rel] & PATH_LITERAL_NEEDS):
            continue
        elif (site.narrow is Narrow.SHARPEN_BY_OWN_TYPE and own_type is not None
                and own_type.search(site.text)):
            # A static field of a type the submission or State A declares is the shape a
            # hand-written singleton takes; a static logger or constant is not.
            site = Site(site.rel, site.line, "static-field-of-own-type", site.text, site.items,
                        site.wide)
        kept.append(site)
    return kept


def kind_codes(kinds: Iterable[str]) -> dict[str, str]:
    """A short code per site kind, so a file's site list costs lines, not kind names."""
    codes: dict[str, str] = {}
    for kind in sorted(set(kinds)):
        base = "".join(word[0] for word in re.split(r"[-_]", kind)).upper()
        code, n = base, 1
        while code in codes.values():
            n += 1
            code = f"{base}{n}"
        codes[kind] = code
    return codes


def inventory(byte_facts: dict[str, dict[str, list[str]]], prefix: str, shape: dict[str, list[str]],
              sites: list[Site], codes: dict[str, str], jar_note: str) -> list[str]:
    """The shared inventories: one copy of every fact, which the per-item blocks then name by kind.

    Every judged item of a two-stage bundle reads one packet, so a fact that informs five items is
    written once here and claimed five times below, instead of being repeated five times.
    """
    out = ["--- shared inventory 1: static bytecode facts of the built jar's own classes ---",
           f"Read by tests/.verifier/probe/Scan.java with ASM; {jar_note}. No class is loaded or run.",
           f"`~` stands for {prefix or '(no shared package)'}, the package every one of those classes "
           f"shares; `member@n` is a member and the source line the class file records for it.",
           "A class name here is not a path to cite: cite the paths the excerpt blocks name."]
    for kind in sorted(byte_facts):
        classes = byte_facts[kind]
        total = sum(len(details) for details in classes.values())
        out.append(f"[{kind}] {total} fact(s) in {len(classes)} class(es)")
        for number, (cls, details) in enumerate(classes.items()):
            if number >= INVENTORY_LIMIT:
                out.append(f"  ({len(classes) - INVENTORY_LIMIT} further class(es) with {kind} facts)")
                break
            out.append(f"  {cls}: " + "; ".join(details))
    if not byte_facts:
        out.append("(none)")
    out += ["", "--- shared inventory 2: State A's own container annotations, by kind and class ---",
            "State A is fixed. These are the classes and counts the migration had to replace. They "
            "are State A class names, not submission paths. container-injection counts @EJB, @Inject "
            "and @Resource, the points at which the container supplied a collaborator; "
            "container-request-context counts @Context, which supplied per-request JAX-RS context "
            "objects (ResourceInfo, UriInfo, HttpHeaders) and never a collaborator."]
    for kind in sorted(shape):
        rows = shape[kind]
        out.append(f"[{kind}] {sum(int(r.rsplit(': ', 1)[1]) for r in rows)} annotation(s) in "
                   f"{len(rows)} class(es): "
                   + ", ".join(f"{Path(r.rsplit(': ', 1)[0]).stem}:{r.rsplit(': ', 1)[1]}" for r in rows))
    if not shape:
        out.append("(none: State A's tree was not readable)")
    out += ["", "--- shared inventory 3: candidate sites of the source scans, by file ---",
            "One line per submission file that holds a site of a kind whose own line can be a "
            "finding, then its sites as code@line. A site is a line a pattern matched; the patterns "
            "are deliberately wide, so a site is not a finding. Codes: "
            + ", ".join(f"{code}={kind}" for kind, code in sorted(codes.items(), key=lambda p: p[1]))]
    by_file: dict[str, list[Site]] = {}
    for site in sites:
        by_file.setdefault(site.rel, []).append(site)
    quiet: list[str] = []
    loud: dict[str, list[str]] = {}
    for rel in sorted(by_file):
        if not any(s.kind in ROSTER_KINDS for s in by_file[rel]):
            quiet.append(rel)
            continue
        entries = sorted({f"{codes[s.kind]}@{s.line}" for s in by_file[rel]})
        folder, _, name = rel.rpartition("/")
        loud.setdefault(folder + "/" if folder else "", []).append(f"{name} ({len(entries)}): "
                                                                   + " ".join(entries))
    for folder in sorted(loud):
        out.append(f"in {folder or '(top level)'}")
        out += [f"  {row}" for row in loud[folder]]
    if not loud:
        out.append("(none)")
    if quiet:
        out.append(f"A further {len(quiet)} submitted file(s) hold only anchor-kind sites (a "
                   f"construction, a type declaration, a path literal or a field assignment, none of "
                   f"them a finding on its own), under: "
                   + ", ".join(sorted({rel.rsplit('/', 1)[0] + '/' for rel in quiet})))
    out.append("")
    return out


def _dirs(paths: Iterable[str]) -> str:
    """The directories a set of submission paths falls in, with how many files in each."""
    counts: dict[str, int] = {}
    for path in paths:
        folder = path.rsplit("/", 1)[0] + "/" if "/" in path else "(top level)"
        counts[folder] = counts.get(folder, 0) + 1
    shown = sorted(counts)
    text = ", ".join(f"{folder} {counts[folder]}" for folder in shown[:12])
    if len(shown) > 12:
        text += f", and {len(shown) - 12} further directory(ies)"
    return text or "(none)"


def common_path(rows: list[str]) -> str:
    """The directory prefix every one of ``rows`` ("path: count") shares, ending in "/"."""
    paths = [row.split(":", 1)[0] for row in rows]
    if not paths:
        return ""
    shared: list[str] = []
    for column in zip(*[p.split("/")[:-1] for p in paths]):
        if len(set(column)) != 1:
            break
        shared.append(column[0])
    return "/".join(shared) + "/" if shared else ""


def facts_block(item: str, sites: list[Site], byte_facts: dict[str, dict[str, list[str]]],
                shape: dict[str, list[str]]) -> list[str]:
    """One judged item's FACTS block: what the shared inventories establish for it, and its sites."""
    mine = [s for s in sites if item in s.items]
    by_kind: dict[str, list[Site]] = {}
    for site in mine:
        by_kind.setdefault(site.kind, []).append(site)
    kinds = BYTECODE_FOR_ITEM.get(item, ())
    rows = [detail for kind in kinds for details in byte_facts.get(kind, {}).values()
            for detail in details]
    side = sorted({row for kind in ITEM_STATE_A.get(item, ()) for row in shape.get(kind, [])})
    sharp = [k for k in sorted(by_kind) if k in ROSTER_KINDS]
    anchors = [k for k in sorted(by_kind) if k not in ROSTER_KINDS]
    return [
        f"--- FACTS for {item} ---",
        f"inventory 1, kinds {', '.join(kinds) or 'none'}: {len(rows)} fact(s).",
        f"inventory 2, kinds {', '.join(ITEM_STATE_A.get(item, ())) or 'none'}: {len(side)} class(es).",
        f"inventory 3: {len(mine)} site(s) in {len({s.rel for s in mine})} file(s). Kinds whose own "
        f"line can be a finding: "
        + (", ".join(f"{kind} {len(by_kind[kind])}" for kind in sharp) or "none")
        + ". Anchor kinds, never a finding alone: "
        + (", ".join(f"{kind} {len(by_kind[kind])}" for kind in anchors) or "none") + ".",
        "",
    ]


# --------------------------------------------------------------------------------------- the packet

def write_packet(evidence: Path, src: Path, statea: Path, state_a_index: dict[str, str],
                 scan_text_rows: str, state_a_text: Callable[[str], str]) -> bool:
    """Write the packet into ``evidence``; return True when the tree is State A untouched.

    ``evidence`` is emptied first. ``state_a_index`` is tests/.data/statea-tree.sha256, read by the
    caller. ``scan_text_rows`` is probe/Scan.java's output, or "" when the build produced no jar.
    """
    import hashlib
    import shutil

    if evidence.exists():
        shutil.rmtree(evidence)
    evidence.mkdir(parents=True)

    present: set[str] = set()
    added: list[str] = []
    changed: list[str] = []
    for path in scans.walk(src):
        rel = path.relative_to(src).as_posix()
        present.add(rel)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if rel not in state_a_index:
            added.append(rel)
        elif state_a_index[rel] != digest:
            changed.append(rel)
    removed = sorted(set(state_a_index) - present)
    if not added and not changed and not removed:
        # State A untouched, or nothing handed in: Stage 1 zeroes the run through S1-EMPTY and the
        # compiled veto, so this packet is never judged and carries no facts to carry.
        (evidence / "0000.txt").write_text(
            "=== the submission is State A unchanged: no file was added, changed or removed ===\n",
            encoding="utf-8")
        return True

    raw_sites: list[Site] = []
    scanned: list[str] = []
    skipped: dict[str, list[str]] = {}
    declared: set[str] = set()
    bodies: dict[str, tuple[bool, str, str]] = {}
    for is_changed, rel in sorted([(False, r) for r in added] + [(True, r) for r in changed],
                                  key=lambda pair: pair[1]):
        if scans.maven_test_root() in f"/{rel}":
            skipped.setdefault("a Maven test source or test resource", []).append(rel)
            continue
        if not (_is_source(rel) or _is_config(rel)):
            skipped.setdefault("not a source or build file", []).append(rel)
            continue
        raw = scans.read_text(src / rel)
        if raw is None:
            skipped.setdefault("not readable as text", []).append(rel)
            continue
        found = scan_text(rel, raw)
        bodies[rel] = (is_changed, raw, state_a_text(rel) if is_changed else "")
        scanned.append(rel)
        raw_sites += found
        if _is_source(rel):
            declared.update(DECLARED_TYPE.findall(raw))

    byte_facts, prefix = bytecode_facts(parse_scan(scan_text_rows)) if scan_text_rows else ({}, "")
    jar_note = ("read from the one Spring Boot jar the graded build produced"
                if scan_text_rows else
                "the graded build produced no Spring Boot jar to read, so every item rests on the "
                "source scans, State A and the excerpts alone")
    shape = state_a_shape(statea, scans.walk) if statea.is_dir() else {}
    container = {Path(row.split(":", 1)[0]).stem
                 for rows in shape.values() for row in rows}
    sites = filter_sites(raw_sites, declared, container)

    facts: list[str] = [
        "=== FACTS ===",
        "Three deterministic sources, inventoried once below and then claimed by each judged item: the",
        "source scans of tests/.verifier/facts.py over every submitted source that is new or changed",
        "against State A; the static bytecode facts tests/.verifier/probe/Scan.java reads out of the",
        "built jar's own classes with ASM; and State A's own container annotations, which are fixed.",
        "",
    ]
    codes = kind_codes(site.kind for site in sites)
    facts += inventory(byte_facts, prefix, shape, sites, codes, jar_note)
    facts.append("=== FACTS per judged item ===")
    facts.append("One block per judged item, naming the inventory entries above that the item rests "
                 "on, with their counts. Each criterion states for itself what its facts establish "
                 "and what judgement they leave; this section only says where those facts are.")
    for item in ITEMS:
        facts += facts_block(item, sites, byte_facts, shape)

    order = excerpt_order(sites, bodies)
    cap = file_cap(len(order))
    written: list[tuple[str, str]] = []
    used = 0
    dropped: list[str] = []
    for rel in order:
        is_changed, raw, old = bodies[rel]
        marked = changed_lines(old, raw) if is_changed else None
        block = excerpt(rel, is_changed, raw, [s for s in sites if s.rel == rel], marked, cap)
        if used + len(block) > EXCERPT_BUDGET and written:
            dropped.append(rel)
            continue
        used += len(block)
        written.append((rel, block))
    written.sort()

    header = [
        "=== how this packet is laid out ===",
        "Three parts follow, in this order.",
        "1. FACTS. Three shared inventories, then one block per judged item headed",
        "   `--- FACTS for <item id> ---` that names the inventory entries that item rests on. A",
        "   candidate site is a line a pattern matched. It is not a verdict: the patterns are",
        "   deliberately wide, so that an act cannot be hidden by writing it in an unusual form, and a",
        "   site may be perfectly correct code.",
        "2. EXCERPTS. The submitted code around those candidate sites, one block per submission file,",
        "   headed `=== submission file: <path> (added|changed against State A) ===`. Each shown line",
        "   starts with its line number in the submission file, then `+|` when the line is new or",
        "   changed against State A or ` |` when it is unchanged. A `@@ lines a-b of n` line marks a",
        "   jump, so the lines around a site are shown and the rest of the file is not.",
        "3. This index.",
        "A citation has three parts: a submission path as a block names it, a numbered line from that",
        "block, and that line's text without its number and marker, quoted verbatim. Write it as",
        "`path:line: \"quote\"`.",
        "Files the index lists as carried over unchanged are State A's own code, which the submission",
        "did not touch; their text is not repeated here.",
        "",
        "=== index: the submission tree against State A ===",
        f"added: {len(added)} file(s). changed: {len(changed)}. removed: {len(removed)}. "
        f"carried over unchanged: {len(present) - len(added) - len(changed)}.",
        f"scanned for candidate sites: {len(scanned)} file(s), under " + _dirs(scanned),
        f"excerpted ({len(written)}): " + ", ".join(rel for rel, _ in written),
        f"holding sites but not excerpted: {len(dropped)} file(s), under " + _dirs(dropped)
        + ". Their sites are named in inventory 3, which gives the path and line of each.",
    ]
    for reason in sorted(skipped):
        header.append(f"not scanned, {reason}: {len(skipped[reason])} file(s), under "
                      + _dirs(skipped[reason]))
    header.append("The removed and added files no scan reads are the front-end, compose and database "
                  "assets of the move off the retired stack, and the test sources. No judged item is "
                  "about them: every judged item is about the migrated application's own code and "
                  "build, which is what the scans, the bytecode facts and the excerpts cover.")
    (evidence / "0000.txt").write_text("\n".join(header) + "\n", encoding="utf-8")
    (evidence / "0001.txt").write_text("\n".join(facts) + "\n", encoding="utf-8")
    for number, (_rel, block) in enumerate(written, start=2):
        (evidence / f"{number:04d}.txt").write_text(block, encoding="utf-8")
    return not added and not changed and not removed
