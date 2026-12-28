import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

const gateway = process.env.GATEWAY_URL || "http://127.0.0.1:8000";

export default {
  turbopack: { root: dirname(fileURLToPath(import.meta.url)) },
  // The page calls /api/..., and Next.js passes it on to the gateway.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${gateway}/:path*` }];
  },
};
