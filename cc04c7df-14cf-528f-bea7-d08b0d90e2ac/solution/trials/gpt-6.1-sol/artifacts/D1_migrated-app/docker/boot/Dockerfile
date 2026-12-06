FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/folding-stats.jar /app/folding-stats.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/folding-stats.jar"]
