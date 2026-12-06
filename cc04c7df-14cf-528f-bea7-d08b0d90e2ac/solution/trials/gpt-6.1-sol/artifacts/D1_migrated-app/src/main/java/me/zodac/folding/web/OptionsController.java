package me.zodac.folding.web;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.*;
@RestController
public class OptionsController {
    @RequestMapping(path="/debug/caches", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options0() { return ResponseEntity.ok().header("Allow","POST, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("POST, OPTIONS"); }
    @RequestMapping(path="/debug/lars", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options1() { return ResponseEntity.ok().header("Allow","POST, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("POST, OPTIONS"); }
    @RequestMapping(path="/hardware", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options2() { return ResponseEntity.ok().header("Allow","HEAD, POST, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, POST, GET, OPTIONS"); }
    @RequestMapping(path="/hardware/batch", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options3() { return ResponseEntity.ok().header("Allow","HEAD, DELETE, POST, GET, OPTIONS, PUT").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, DELETE, POST, GET, OPTIONS, PUT"); }
    @RequestMapping(path="/hardware/fields", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options4() { return ResponseEntity.ok().header("Allow","HEAD, DELETE, GET, OPTIONS, PUT").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, DELETE, GET, OPTIONS, PUT"); }
    @RequestMapping(path="/hardware/{hardwareId}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options5() { return ResponseEntity.ok().header("Allow","HEAD, DELETE, GET, OPTIONS, PUT").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, DELETE, GET, OPTIONS, PUT"); }
    @RequestMapping(path="/historic/teams/{teamId}/{year}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options6() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/historic/teams/{teamId}/{year}/{month}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options7() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/historic/teams/{teamId}/{year}/{month}/{day}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options8() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/historic/users/{userId}/{year}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options9() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/historic/users/{userId}/{year}/{month}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options10() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/historic/users/{userId}/{year}/{month}/{day}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options11() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/login/admin", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options12() { return ResponseEntity.ok().header("Allow","POST, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("POST, OPTIONS"); }
    @RequestMapping(path="/results/manual/save", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options13() { return ResponseEntity.ok().header("Allow","POST, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("POST, OPTIONS"); }
    @RequestMapping(path="/results/result/{year}/{month}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options14() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/stats", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options15() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/stats/category", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options16() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/stats/leaderboard", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options17() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
    @RequestMapping(path="/stats/manual/reset", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options18() { return ResponseEntity.ok().header("Allow","POST, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("POST, OPTIONS"); }
    @RequestMapping(path="/stats/manual/update", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options19() { return ResponseEntity.ok().header("Allow","POST, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("POST, OPTIONS"); }
    @RequestMapping(path="/stats/users/{userId}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options20() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS, PATCH").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS, PATCH"); }
    @RequestMapping(path="/teams", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options21() { return ResponseEntity.ok().header("Allow","HEAD, POST, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, POST, GET, OPTIONS"); }
    @RequestMapping(path="/teams/batch", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options22() { return ResponseEntity.ok().header("Allow","HEAD, DELETE, POST, GET, OPTIONS, PUT").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, DELETE, POST, GET, OPTIONS, PUT"); }
    @RequestMapping(path="/teams/fields", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options23() { return ResponseEntity.ok().header("Allow","HEAD, DELETE, GET, OPTIONS, PUT").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, DELETE, GET, OPTIONS, PUT"); }
    @RequestMapping(path="/teams/{teamId}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options24() { return ResponseEntity.ok().header("Allow","HEAD, DELETE, GET, OPTIONS, PUT").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, DELETE, GET, OPTIONS, PUT"); }
    @RequestMapping(path="/users", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options25() { return ResponseEntity.ok().header("Allow","HEAD, POST, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, POST, GET, OPTIONS"); }
    @RequestMapping(path="/users/batch", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options26() { return ResponseEntity.ok().header("Allow","HEAD, DELETE, POST, GET, OPTIONS, PUT").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, DELETE, POST, GET, OPTIONS, PUT"); }
    @RequestMapping(path="/users/{userId}", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options27() { return ResponseEntity.ok().header("Allow","HEAD, DELETE, GET, OPTIONS, PUT").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, DELETE, GET, OPTIONS, PUT"); }
    @RequestMapping(path="/users/{userId}/passkey", method=RequestMethod.OPTIONS)
    public ResponseEntity<String> options28() { return ResponseEntity.ok().header("Allow","HEAD, GET, OPTIONS").header("Content-Type","text/plain;charset=UTF-8").body("HEAD, GET, OPTIONS"); }
}
