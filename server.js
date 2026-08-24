const path = require('path');
const express = require('express');
const http = require('http');
const { Server } = require('socket.io');
const { recognize } = require('./ocrClient');

const app = express();
const server = http.createServer(app);
const io = new Server(server);

app.use(express.static(path.join(__dirname, 'public')));

io.on('connection', (socket) => {
  console.log(`[socket] connected: ${socket.id}`);
  let busy = false;

  socket.on('frame', async ({ image, ts }) => {
    if (busy) return;
    busy = true;
    try {
      const text = await recognize(image);
      io.emit('ocr-result', { text, ts, socketId: socket.id });
    } catch (err) {
      io.emit('ocr-result', { text: `[ERROR] ${err.message}`, ts, socketId: socket.id });
    } finally {
      busy = false;
    }
  });

  socket.on('disconnect', () => {
    console.log(`[socket] disconnected: ${socket.id}`);
  });
});

const PORT = process.env.PORT || 8000;
server.listen(PORT, () => {
  console.log(`Server running on http://localhost:${PORT}`);
});
