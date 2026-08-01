import type { NextConfig } from "next";

// Question-crop images are served as presigned Supabase Storage URLs
// (app/core/storage.py's presigned_url) — next/image needs the host
// allowlisted. Derived from the same env var the Supabase clients already use.
const supabaseHostname = process.env.NEXT_PUBLIC_SUPABASE_URL
  ? new URL(process.env.NEXT_PUBLIC_SUPABASE_URL).hostname
  : undefined;

const nextConfig: NextConfig = {
  transpilePackages: ["@conceptdna/shared-types"],
  images: {
    remotePatterns: supabaseHostname
      ? [{ protocol: "https", hostname: supabaseHostname, pathname: "/storage/v1/object/sign/**" }]
      : [],
  },
};

export default nextConfig;
