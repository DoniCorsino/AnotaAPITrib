# Contexto de build: a raiz do repositório (ver docker-compose.yml).
# Estágios: db (gera o SQLite uma vez, usado pelas duas calculadoras) -> build-* -> runtime-*.

ARG JDK=maven:3.9-eclipse-temurin-25
ARG JRE=eclipse-temurin:25-jre

# ---------- banco de dados (Flyway), idêntico para as duas calculadoras ----------
FROM ${JDK} AS db
WORKDIR /build
COPY calculadora-rtc-regime-regular/pom.xml ./
COPY calculadora-rtc-regime-regular/flyway flyway
RUN mkdir -p calculadora/db \
 && mvn -B -q flyway:migrate -Dflyway.configFiles=./flyway/flyway-pro.conf --errors \
 && test -s calculadora/db/calculadora-pro.db

# ---------- regime regular ----------
FROM ${JDK} AS build-regime
WORKDIR /build
COPY calculadora-rtc-regime-regular/pom.xml ./
RUN mvn -B -q dependency:go-offline
COPY calculadora-rtc-regime-regular/src src
RUN mvn -B -q -DskipTests package

FROM ${JRE} AS runtime-regime
RUN useradd --system --uid 10001 --create-home app
WORKDIR /app
COPY --from=build-regime /build/target/api-regime-geral.jar app.jar
COPY --from=db /build/calculadora/db calculadora/db
USER app
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75 -XX:-UseBASE64Intrinsics"
EXPOSE 8080
ENTRYPOINT ["java", "-Dspring.profiles.active=offline", "-jar", "app.jar"]

# ---------- Simples Nacional ----------
FROM ${JDK} AS build-simples
WORKDIR /build
COPY calculadora-rtc-simples-nacional/pom.xml ./
RUN mvn -B -q dependency:go-offline
COPY calculadora-rtc-simples-nacional/src src
RUN mvn -B -q -DskipTests package

FROM ${JRE} AS runtime-simples
RUN useradd --system --uid 10001 --create-home app
WORKDIR /app
COPY --from=build-simples /build/target/api-simples-nacional.jar app.jar
COPY --from=db /build/calculadora/db calculadora/db
USER app
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75 -XX:-UseBASE64Intrinsics"
EXPOSE 8082
ENTRYPOINT ["java", "-Dspring.profiles.active=offline", "-jar", "app.jar"]
