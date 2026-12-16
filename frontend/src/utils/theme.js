const THEME_STORAGE_KEY = "careerpilot_theme";

let mediaListener = null;

function resolveEffectiveDark(mode) {
  if (mode === "dark") return true;
  if (mode === "light") return false;
  return Boolean(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
}

export function getStoredThemePreference() {
  try {
    const val = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (val === "dark" || val === "light" || val === "system") return val;
  } catch {
    // Ignore storage error
  }
  return "light";
}

export function applyThemePreference(mode = "light") {
  const normalized = mode === "dark" || mode === "system" ? mode : "light";
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, normalized);
  } catch {
    // Ignore storage error
  }

  const root = document.documentElement;
  const updateClass = () => {
    if (resolveEffectiveDark(normalized)) {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
  };

  if (mediaListener && window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: dark)").removeEventListener("change", mediaListener);
    mediaListener = null;
  }

  updateClass();
  if (normalized === "system" && window.matchMedia) {
    mediaListener = () => updateClass();
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", mediaListener);
  }
  return normalized;
}

export function initThemeFromStorage() {
  return applyThemePreference(getStoredThemePreference());
}
