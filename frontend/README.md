# MedVision AI — frontend

React 18, TypeScript, Vite, Tailwind, Supabase JS, Recharts.

```bash
npm ci
cp .env.example .env.local   # VITE_SUPABASE_URL, VITE_SUPABASE_PUBLISHABLE_KEY, VITE_API_BASE_URL
npm run dev                  # http://localhost:5173
npm run typecheck && npm run lint && npm run build
```

- `src/lib/api.ts` — every backend call, with the user's access token attached
- `src/context/` — auth (Supabase session + profile), theme, toasts, platform (modules, assistant panel)
- `src/pages/` — routed screens; `src/pages/auth/` — sign in, sign up, password reset
- `src/components/` — layout, imaging viewer/uploader, assistant, charts, UI primitives

Colours are CSS variables in `src/index.css` (light and dark), exposed to Tailwind in `tailwind.config.js`.
