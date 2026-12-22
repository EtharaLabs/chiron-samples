FROM maven:3.8.6-openjdk-17 AS builder

# Build the stubbed external endpoints
RUN mkdir --parents /folding-stats/

# Copy source code
# Adding and building each module incrementally so we can retain some docker caches when building for tests
COPY ./pom.xml /folding-stats/pom.xml
RUN cd /folding-stats/ && mvn install -Pdocker && cd /

COPY ./folding-stats-api/pom.xml /folding-stats/folding-stats-api/pom.xml
COPY ./folding-stats-api/src/main /folding-stats/folding-stats-api/src/main
RUN cd /folding-stats/folding-stats-api && mvn install --projects . && cd /

COPY ./stubbed-folding-endpoints/pom.xml /folding-stats/stubbed-folding-endpoints/pom.xml
COPY ./stubbed-folding-endpoints/src/main /folding-stats/stubbed-folding-endpoints/src/main
RUN cd /folding-stats/stubbed-folding-endpoints && mvn install --projects . && cd /

# Build and output final artifact
RUN mkdir --parents /opt/folding-stats/ && \
    mv /folding-stats/stubbed-folding-endpoints/target/stubbed-folding-endpoints-*.jar /opt/folding-stats/stubbed-folding-endpoints.jar && \
    rm -rf /folding-stats/

FROM eclipse-temurin:17-jre

USER root
RUN apt-get update && apt-get upgrade --yes && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --shell /bin/bash folding
COPY --from=builder --chown=folding:folding /opt/folding-stats/stubbed-folding-endpoints.jar \
    /opt/folding-stats/stubbed-folding-endpoints.jar

USER folding
WORKDIR /home/folding
EXPOSE 8080
ENTRYPOINT ["/bin/sh", "-c", "exec java -jar /opt/folding-stats/stubbed-folding-endpoints.jar 8080"]
