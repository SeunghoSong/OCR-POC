FROM node:20-alpine

# git-sync.js가 내부적으로 `git pull`을 실행하므로 git CLI 필요
RUN apk add --no-cache git

WORKDIR /app

COPY package*.json ./
RUN npm install --omit=dev

COPY server.js db.js watcher.js git-sync.js ./

CMD ["node", "server.js"]
