/** Token storage — localStorage with SSR guard. Never logs tokens. */

const ACCESS_KEY = "bunkos_access";
const REFRESH_KEY = "bunkos_refresh";
const TENANT_KEY = "bunkos_tenant";

const isBrowser = typeof window !== "undefined";

export const tokenStore = {
  getAccess: (): string | null => (isBrowser ? localStorage.getItem(ACCESS_KEY) : null),
  getRefresh: (): string | null => (isBrowser ? localStorage.getItem(REFRESH_KEY) : null),
  getTenant: (): string | null => (isBrowser ? localStorage.getItem(TENANT_KEY) : null),

  set: (access: string, refresh: string, tenant: string): void => {
    if (!isBrowser) return;
    localStorage.setItem(ACCESS_KEY, access);
    localStorage.setItem(REFRESH_KEY, refresh);
    localStorage.setItem(TENANT_KEY, tenant);
  },

  clear: (): void => {
    if (!isBrowser) return;
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
    localStorage.removeItem(TENANT_KEY);
  },
};
