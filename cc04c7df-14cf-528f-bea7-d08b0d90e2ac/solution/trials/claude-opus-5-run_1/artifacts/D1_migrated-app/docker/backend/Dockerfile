FROM maven:3.8.6-openjdk-17 AS builder

# Build folding-stats
RUN mkdir --parents /folding-stats/

# Copy source code
# Adding and building each module incrementally so we can retain some docker caches when building for tests
COPY ./pom.xml /folding-stats/pom.xml
RUN cd /folding-stats/ && mvn install -Pdocker && cd /

COPY ./folding-stats-api/pom.xml /folding-stats/folding-stats-api/pom.xml
COPY ./folding-stats-api/src/main /folding-stats/folding-stats-api/src/main
RUN cd /folding-stats/folding-stats-api && mvn install --projects . && cd /

COPY ./folding-stats-client-library-java/pom.xml /folding-stats/folding-stats-client-library-java/pom.xml
COPY ./folding-stats-client-library-java/src/main /folding-stats/folding-stats-client-library-java/src/main
RUN cd /folding-stats/folding-stats-client-library-java && mvn install --projects . && cd /

COPY ./folding-stats-jar/pom.xml /folding-stats/folding-stats-jar/pom.xml
COPY ./folding-stats-jar/src/main /folding-stats/folding-stats-jar/src/main
RUN cd /folding-stats/folding-stats-jar && mvn install --projects . && cd /

COPY ./folding-stats-rest/pom.xml /folding-stats/folding-stats-rest/pom.xml
COPY ./folding-stats-rest/src/main /folding-stats/folding-stats-rest/src/main
RUN cd /folding-stats/folding-stats-rest && mvn install --projects . && cd /

# Build and output final artifact
RUN mkdir --parents /opt/folding-stats/ && \
    mv /folding-stats/folding-stats-rest/target/folding-stats-rest-*.jar /opt/folding-stats/folding-stats.jar && \
    rm -rf /folding-stats/

FROM eclipse-temurin:17-jre

# Updating system packages, and adding curl for the container healthcheck
USER root
RUN apt-get update && apt-get upgrade --yes && apt-get install --yes --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

# The application does not need (or want) any privileges, so it runs as an ordinary user
RUN useradd --create-home --shell /bin/bash folding
COPY --from=builder --chown=folding:folding /opt/folding-stats/folding-stats.jar /opt/folding-stats/folding-stats.jar

USER folding
# Set default directory to the home directory of the user running the application, where its logs are written
WORKDIR /home/folding
EXPOSE 8080
ENTRYPOINT ["/bin/sh", "-c", "exec java ${JAVA_OPTS} -jar /opt/folding-stats/folding-stats.jar"]
