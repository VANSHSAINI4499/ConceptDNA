"use client";

import { useRouter } from "next/navigation";
import PhoneOtpWidget from "@/components/auth/PhoneOtpWidget";

export default function VerifyPhoneClient({ accessToken }: { accessToken: string }) {
  const router = useRouter();

  return (
    <PhoneOtpWidget
      accessToken={accessToken}
      onVerified={() => {
        router.push("/student");
        router.refresh();
      }}
    />
  );
}
