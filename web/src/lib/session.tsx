import { createContext, useContext, type ReactNode } from "react";
import type { Me } from "../api/types";

const Ctx = createContext<Me | null>(null);

export function SessionProvider({ me, children }: { me: Me; children: ReactNode }) {
  return <Ctx.Provider value={me}>{children}</Ctx.Provider>;
}

export function useMe(): Me {
  const m = useContext(Ctx);
  if (!m) throw new Error("useMe outside SessionProvider");
  return m;
}

export function useCan() {
  const me = useMe();
  return (perm: string) => me.permissions.includes(perm);
}
