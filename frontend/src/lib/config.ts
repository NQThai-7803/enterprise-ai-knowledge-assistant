export const appConfig = {
  appName: import.meta.env.VITE_APP_NAME || "Enterprise AI Knowledge Assistant",
  // Unset: the dev API. "": the page's own origin (a same-origin proxy, DEMO.md). Absolute: as given.
  apiBaseUrl: trimTrailingSlash(
    import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000",
  ),
  apiPrefix: "/api/v1",
  // The backend's max_upload_size_mb (app/core/config.py, default 25). Keep the two in step.
  // TODO(BR-19): read it from the API once an endpoint returns it.
  maxUploadSizeMb: 25,
};

function trimTrailingSlash(value: string): string {
  return value.replace(/\/+$/, "");
}
