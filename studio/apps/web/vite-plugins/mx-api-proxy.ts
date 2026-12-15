import type { Plugin } from "vite";

/** Proxy /api/mx/* to MarketXyn Bedrock API server (default 8787). */
export function mxApiProxy(): Plugin {
  const target = process.env.MX_API_URL || "http://127.0.0.1:8787";
  return {
    name: "marketxyn-api-proxy",
    config() {
      return {
        server: {
          proxy: {
            "/api/mx": {
              target,
              changeOrigin: true,
            },
          },
        },
      };
    },
  };
}
