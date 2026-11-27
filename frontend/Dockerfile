# Etapa de desarrollo: la usa docker-compose (target: dev) con `npm run dev`.
FROM node:20-alpine AS dev
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install
COPY . .

# Compilación para producción. La API se llama en el mismo origen (/api) y nginx la
# reenvía al backend, así que no hace falta CORS ni conocer la URL del backend al compilar.
FROM dev AS build
ENV VITE_API_BASE_URL=/api
# Muestra el botón «Llenar con una persona de prueba» (despliegue de demostración).
ENV VITE_DEMO_TOOLS=true
RUN npm run build

# Producción (Cloud Run): nginx sirve la SPA y hace de proxy de /api hacia el backend.
# La imagen oficial sustituye ${PORT}, ${BACKEND_URL} y ${BACKEND_HOST} al arrancar.
FROM nginx:1.27-alpine AS prod
ENV PORT=8080
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
