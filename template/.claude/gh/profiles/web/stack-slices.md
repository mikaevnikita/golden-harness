# Profile web: Stack slices

Round 1 is language: TypeScript (strict) by default; plain JavaScript only with a reason. Then,
in this order (skip and say why; show what the framework settles):
1. framework (React, Vue, Svelte, Angular, Solid…) and meta-framework (Next.js, Nuxt,
   SvelteKit, Remix/React Router, Astro, none);
2. rendering: SSR / SPA / SSG / hybrid per route, and where it runs (Node, edge, static
   hosting);
3. state: server state (TanStack Query, SWR, RTK Query, Apollo) vs client state (component
   state, Zustand, Pinia, Redux Toolkit, signals);
4. routing (the framework's router, TanStack Router, React Router);
5. styling and the design system: CSS Modules / Tailwind / CSS-in-JS / vanilla-extract;
   component library or own (Radix, shadcn/ui, MUI, Vuetify); design tokens (Style
   Dictionary, Tokens Studio, Figma variables);
6. forms and validation mirroring the contract (React Hook Form, TanStack Form, VeeValidate;
   Zod / Valibot schemas);
7. API client generated from `api/openapi.yaml` (openapi-typescript + openapi-fetch, orval,
   Kiota, openapi-generator);
8. i18n (i18next / react-intl / vue-i18n / Paraglide; ICU messages; locale formatting with
   `Intl`);
9. test runner (Vitest, Jest);
10. component tests (Testing Library; Storybook interaction tests; Vitest browser mode);
11. E2E (Playwright; Cypress);
12. visual regression (Playwright `toHaveScreenshot`, Storybook + Chromatic / Loki / Lost
    Pixel);
13. accessibility checks (axe-core: `@axe-core/playwright`, vitest-axe; eslint-plugin-jsx-a11y);
14. lint, format, types (ESLint, Prettier or Biome, `tsc --strict`), architecture checks
    (dependency-cruiser, eslint-plugin-boundaries), dependency audit (`npm audit`, osv-scanner);
15. bundler and dev server (Vite, Turbopack/webpack via the framework, Rspack, esbuild);
16. error/crash reporting and analytics (Sentry, OpenTelemetry web, PostHog, Plausible; none);
17. feature flags (none / configuration / OpenFeature web SDK with a provider);
18. hosting and deploy (static CDN, Vercel/Netlify/Cloudflare, a container behind the backend).
