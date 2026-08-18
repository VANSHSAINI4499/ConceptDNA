"use client";

import React, { createContext, useContext, useState } from "react";
import type { ProfileResponse } from "@/shared/services";

interface StudentContextType {
  profile: ProfileResponse | null;
  setProfile: (profile: ProfileResponse | null) => void;
  accessToken: string | null;
}

const StudentContext = createContext<StudentContextType>({
  profile: null,
  setProfile: () => {},
  accessToken: null,
});

export const StudentProvider: React.FC<{
  profile: ProfileResponse | null;
  accessToken: string | null;
  children: React.ReactNode;
}> = ({ profile: initialProfile, accessToken, children }) => {
  const [profile, setProfile] = useState<ProfileResponse | null>(initialProfile);

  return (
    <StudentContext.Provider value={{ profile, setProfile, accessToken }}>
      {children}
    </StudentContext.Provider>
  );
};

export const useStudent = () => useContext(StudentContext);
