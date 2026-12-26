import { useEffect, useRef, useState } from "react";

const prefix = "gambit:tab:v1:";
const navigationEvent = "gambit-navigation";
const navigationKeys = ["workspace-page", "practice-tag", "review-id", "review-target",
  "learnings-section", "selected-gambit", "opening-lesson", "endgame-lesson", "concept-lesson:", "pattern-lesson"];
const isNavigationKey = (key: string) => navigationKeys.some(k => k.endsWith(":") ? key.startsWith(k) : key === k);
let pending: ReturnType<typeof setTimeout> | undefined;

export function readTab<T>(key: string, fallback: T): T {
  try {
    const value = sessionStorage.getItem(prefix + key);
    return value === null ? fallback : JSON.parse(value) as T;
  } catch { return fallback; }
}

export function writeTab(key: string, value: unknown) {
  try { sessionStorage.setItem(prefix + key, JSON.stringify(value)); } catch { /* Storage may be disabled or full. */ }
}

function navigationSnapshot(): Record<string, unknown> {
  const snapshot: Record<string, unknown> = {};
  try {
    for (let i = 0; i < sessionStorage.length; i++) {
      const full = sessionStorage.key(i);
      if (!full?.startsWith(prefix)) continue;
      const key = full.slice(prefix.length);
      if (!isNavigationKey(key)) continue;
      const value = readTab<unknown>(key, null);
      if (value !== null) snapshot[key] = value;
    }
  } catch { /* Storage may be disabled. */ }
  return Object.fromEntries(Object.entries(snapshot).sort(([a], [b]) => a.localeCompare(b)));
}

function scheduleHistory() {
  if (pending !== undefined) clearTimeout(pending);
  // Several state changes can describe one navigation, such as opening a review.
  pending = setTimeout(() => {
    pending = undefined;
    const snapshot = navigationSnapshot();
    if (JSON.stringify(history.state?.gambitNavigation) !== JSON.stringify(snapshot)) {
      history.pushState({ gambitNavigation: snapshot }, "", location.href);
    }
  }, 0);
}

export function initializeHistory() {
  const existing = history.state?.gambitNavigation as Record<string, unknown> | undefined;
  if (existing) restoreNavigation(existing);
  else {
    writeTab("workspace-page", readTab("workspace-page", "analysis"));
    history.replaceState({ gambitNavigation: navigationSnapshot() }, "", location.href);
  }
  window.addEventListener("popstate", event => {
    if (pending !== undefined) { clearTimeout(pending); pending = undefined; }
    if (event.state?.gambitNavigation) {
      restoreNavigation(event.state.gambitNavigation);
      window.dispatchEvent(new Event(navigationEvent));
    }
  });
}

function restoreNavigation(snapshot: Record<string, unknown>) {
  try {
    const remove: string[] = [];
    for (let i = 0; i < sessionStorage.length; i++) {
      const full = sessionStorage.key(i);
      if (full?.startsWith(prefix) && isNavigationKey(full.slice(prefix.length))) remove.push(full);
    }
    remove.forEach(key => sessionStorage.removeItem(key));
    for (const [key, value] of Object.entries(snapshot)) if (isNavigationKey(key)) writeTab(key, value);
  } catch { /* Storage may be disabled. */ }
}

export function clearTab() {
  if (pending !== undefined) { clearTimeout(pending); pending = undefined; }
  try {
    for (let i = sessionStorage.length - 1; i >= 0; i--) {
      const key = sessionStorage.key(i);
      if (key?.startsWith(prefix)) sessionStorage.removeItem(key);
    }
  } catch { /* Storage may be disabled. */ }
}

// Navigation state participates in browser history. Other state only survives refresh.
export function useTabState<T>(key: string, initial: T, navigation = false) {
  const fallback = useRef(initial);
  const [value, setValue] = useState<T>(() => readTab(key, initial));
  useEffect(() => {
    writeTab(key, value);
    if (navigation) scheduleHistory();
  }, [key, value, navigation]);
  useEffect(() => {
    if (!navigation) return;
    const restore = () => setValue(readTab(key, fallback.current));
    window.addEventListener(navigationEvent, restore);
    return () => window.removeEventListener(navigationEvent, restore);
  }, [key, navigation]);
  return [value, setValue] as const;
}
