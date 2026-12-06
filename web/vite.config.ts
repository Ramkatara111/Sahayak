import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // during `npm run dev`, forward API calls to `uvicorn api.main:app` on port 8000
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
