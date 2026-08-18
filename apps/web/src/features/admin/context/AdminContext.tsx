"use client";

import React, { createContext, useContext } from "react";
import type { Profile } from "@conceptdna/shared-types";

interface AdminContextType {
  profile: Profile | null;
  accessToken: string | null;
}

const AdminContext = createContext<AdminContextType>({
  profile: null,
  accessToken: null,
});

export const AdminProvider: React.FC<{
  profile: Profile | null;
  accessToken: string | null;
  children: React.ReactNode;
}> = ({ profile, accessToken, children }) => {
  return (
    <AdminContext.Provider value={{ profile, accessToken }}>
      {children}
    </AdminContext.Provider>
  );
};

export const useAdmin = () => useContext(AdminContext);
