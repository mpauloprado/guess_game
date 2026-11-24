# Frontend React servido pelo NGINX
# Etapa 1 compila o React com Node 18; a imagem final só tem o NGINX.
# O build roda a partir da raiz do repositório (usa frontend/ e nginx/).
ARG NODE_VERSION=18.20.8
ARG NGINX_VERSION=1.28

FROM node:${NODE_VERSION}-alpine AS build
WORKDIR /app

COPY frontend/package.json frontend/package-lock.json ./
# --ignore-scripts evita baixar o Cypress, que não é usado no build
RUN npm ci --ignore-scripts --no-audit --no-fund

COPY frontend/ ./
# o React chama a API em /api, no próprio NGINX
ARG REACT_APP_BACKEND_URL=/api
ENV REACT_APP_BACKEND_URL=${REACT_APP_BACKEND_URL}
RUN npm run build

FROM nginx:${NGINX_VERSION}-alpine
COPY nginx/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build /usr/share/nginx/html

EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/nginx-health || exit 1
