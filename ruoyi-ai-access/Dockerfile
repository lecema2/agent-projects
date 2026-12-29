FROM maven:3.9.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
RUN mvn -B -DskipTests dependency:go-offline
COPY src src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build /workspace/target/knowledge-access-service-1.0.0.jar /app/knowledge.jar
ENV APP_BIND=0.0.0.0
USER 10001
EXPOSE 8080
ENTRYPOINT ["java","-jar","/app/knowledge.jar"]
