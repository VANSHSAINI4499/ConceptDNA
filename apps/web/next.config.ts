import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  transpilePackages: ["@conceptdna/shared-types"],
};

export default nextConfig;
