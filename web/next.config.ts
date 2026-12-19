import type { NextConfig } from "next";
import path from "node:path";

const nextConfig: NextConfig = {
  // The repo root has no lockfile of its own; pin the workspace to web/.
  turbopack: { root: path.resolve(__dirname) },
  poweredByHeader: false,
};

export default nextConfig;
