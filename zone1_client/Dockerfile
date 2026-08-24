FROM node:20-alpine

WORKDIR /app

COPY package*.json ./
RUN npm install --omit=dev

COPY server.js ocrClient.js ./
COPY public ./public

ENV PORT=8000
EXPOSE 8000

CMD ["node", "server.js"]
