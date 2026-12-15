# =====================================================================
# CRBS 比赛版 · 演示镜像（单容器：Spring Boot + H2 + 前端静态资源）
# ---------------------------------------------------------------------
# 构建上下文：比赛版根目录（本 Dockerfile 所在目录）
#   docker build -t crbs-demo .
#   docker run --rm -p 8080:8080 crbs-demo
#   docker run --rm -p 8080:8080 -v crbs-demo-data:/app/data crbs-demo
#
# 说明：
#   1) 多阶段构建：maven:3.9-eclipse-temurin-17 打包 → eclipse-temurin:17-jre 运行；
#   2) jar 内已含前端静态资源（Maven resources 插件把 booking-frontend 复制到
#      classpath:/static），单端口直接访问 / 与 /api/**（同源，不依赖 CORS）；
#   3) 默认 demo profile（H2 文件库）；/app/data 可挂载；entrypoint 每次启动清空
#      H2 文件（演示数据每次启动重置，种子 6 用户 / 5 开放+1 下线场地 / 8 时段 / 8 预约）；
#   4) 云数据库模式（不重建表）：
#        docker run -p 8080:8080 \
#          -e SPRING_PROFILES_ACTIVE=mysql \
#          -e DB_URL='jdbc:mysql://<host>:3306/campus_booking?useUnicode=true&characterEncoding=UTF-8&serverTimezone=Asia/Shanghai&useSSL=false&allowPublicKeyRetrieval=true' \
#          -e DB_USERNAME=... -e DB_PASSWORD=... -e APP_TOKEN_SECRET=... crbs-demo
#      （需先把 sql/01_schema.sql + sql/02_seed.sql 导入该云数据库）
#   5) Railway / Render / Sealos / Zeabur 均会自动注入 PORT 环境变量，
#      应用侧 `server.port: ${PORT:8080}` 会监听平台指定端口。
# =====================================================================

# ---------- 阶段 1：Maven 构建 ----------
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /build

# 先只拷 pom 预热依赖缓存（失败不阻断：后续 package 会重新解析）
COPY booking-backend/pom.xml booking-backend/pom.xml
RUN mvn -B -f booking-backend/pom.xml dependency:go-offline -DskipTests || true

# 再拷源码与前端静态页面（前端由 Maven resources 插件复制进 jar 的 static/）
COPY booking-backend/src booking-backend/src
COPY booking-frontend booking-frontend
RUN mvn -B -f booking-backend/pom.xml clean package -DskipTests

# ---------- 阶段 2：运行时 ----------
FROM eclipse-temurin:17-jre
WORKDIR /app

# 非 root 运行（uid 10001）；/app/data 为 H2 数据目录（可挂卷）
RUN groupadd --system --gid 10001 crbs \
 && useradd --system --uid 10001 --gid crbs --home-dir /app --no-create-home --shell /usr/sbin/nologin crbs \
 && mkdir -p /app/data \
 && chown -R crbs:crbs /app

COPY --from=build --chown=crbs:crbs /build/booking-backend/target/booking-backend-1.0.0.jar /app/app.jar
COPY --chown=crbs:crbs deploy/docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh

# 默认演示模式；PORT 由平台注入（本地 docker run 默认 8080）；JVM 适配 512MB 小规格容器
ENV SPRING_PROFILES_ACTIVE=demo \
    PORT=8080 \
    TZ=Asia/Shanghai \
    DEMO_DB_PATH=/app/data/crbs \
    JAVA_OPTS="-XX:MaxRAMPercentage=60 -XX:+UseSerialGC -Dfile.encoding=UTF-8 -Duser.timezone=Asia/Shanghai"

EXPOSE 8080

USER crbs
ENTRYPOINT ["/app/docker-entrypoint.sh"]
