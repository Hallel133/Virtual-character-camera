// Follow the OS light/dark setting (the design system switches on
// data-theme). ?theme=light|dark forces one (screenshots).
export function applyTheme(): void {
  const forced = new URLSearchParams(location.search).get("theme");
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  const set = () => {
    const dark = forced ? forced === "dark" : media.matches;
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
  };
  set();
  if (!forced) media.addEventListener("change", set);
}
