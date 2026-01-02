import { useEffect, useRef } from "react";

// Single socket instance shared by all hook calls
let socket: WebSocket | null = null;
let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
const listeners = new Set<(msg: any) => void>();

function initialiseWebsockte() {
  if (socket && socket.readyState !== WebSocket.CLOSED) return;

  socket = new WebSocket("ws://localhost:8080/broadcast/ws");

  socket.onopen = () => {
    console.log("Connected to broadcast socket");
  };

  socket.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      console.log("Broadcast received:", data);
      listeners.forEach((listener) => listener(data));
    } catch (err) {
      console.error("Failed to parse WebSocket message:", event.data);
    }
  };

  socket.onclose = () => {
    console.warn("WebSocket disconnected. Reconnecting in 10s...");
    socket = null;
    if (!reconnectTimer) {
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        initialiseWebsockte();
      }, 10000);
    }
  };

  socket.onerror = (err) => {
    console.error("WebSocket error:", err);
    socket?.close();
  };
}

export default function useBroadcastSocket(onMessage?: (msg: any) => void) {
  const onMessageRef = useRef(onMessage);
  onMessageRef.current = onMessage;

  useEffect(() => {
    if (!socket) initialiseWebsockte();

    const listener = (msg: any) => onMessageRef.current?.(msg);
    listeners.add(listener);

    return () => {
      listeners.delete(listener);
      if (listeners.size === 0 && socket) {
        console.log("No listeners remaining, closing WebSocket");
        socket.close();
        socket = null;
      }
    };
  }, []);
}
