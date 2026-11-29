import type { NextConfig } from "next";

// Where the FastAPI backend lives. Browser requests to /api/* are forwarded there.
const backendUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  devIndicators: false,
  // Apple Health exports are tens of MB (zip) and up to ~1 GB as raw XML. The proxy's default is 10 MB.
  experimental: {
    proxyClientMaxBodySize: "1gb",
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/:path*` }];
  },
};

export default nextConfig;
