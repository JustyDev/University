FROM node:22-alpine
WORKDIR /app
COPY --chown=node:node server.mjs ./
RUN mkdir /data && chown node:node /data
USER node
ARG APP_VERSION=0.1.0
ENV PORT=8080 DATA_PATH=/data/tickets.json APP_VERSION=$APP_VERSION
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s CMD node -e "fetch('http://127.0.0.1:8080/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["node", "server.mjs"]
