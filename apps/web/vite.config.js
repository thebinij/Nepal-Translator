import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const target = process.env.TRANSLATOR_API_URL || env.TRANSLATOR_API_URL || "http://localhost:8003";
  const proxy = {
    "/api": {
      target,
      changeOrigin: true,
      timeout: 900000,
      proxyTimeout: 900000
    }
  };
  return {
    server: { port: 3000, strictPort: true, proxy },
    preview: { port: 3000, strictPort: true, proxy }
  };
});
