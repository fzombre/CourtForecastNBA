import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Send every request for /api/... to the Python API (uvicorn on port 8000).
  // The browser only ever talks to Next.js on port 3000, so there are no CORS problems.
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${process.env.API_URL ?? "http://127.0.0.1:8000"}/api/:path*`,
      },
    ];
  },
  // Upcoming & picks used to live at /upcoming; it's the home page ("/") now. Anyone with
  // an old bookmark or link lands on the right page instead of a "page not found".
  // permanent: false sends a temporary redirect (307), so browsers don't remember it for
  // good, in case /upcoming is ever used for something again.
  async redirects() {
    return [{ source: "/upcoming", destination: "/", permanent: false }];
  },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
