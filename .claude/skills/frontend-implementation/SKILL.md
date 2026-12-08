---
name: frontend-implementation
description: Build or update frontend pages and components from a request or reference image while following the project's design and feature structure.
---

1. Inspect the project folders and relevant files before coding. Check how existing pages, routes, layouts, and components are organized.
2. Follow the project's established design. In React TypeScript projects configured with Tailwind CSS, use Tailwind utilities for styling. Add custom CSS only when Tailwind cannot express the required styling cleanly. If neither the project nor the user provides a visual direction, ask the user for one before implementing the UI.
3. Build pages from the user's requirements or reference image. Keep each page focused on composing its UI. Extract repeated or substantial, self-contained UI into the feature's `components/` folder.
4. Use `components/` and `pages/` as the only subfolders inside a feature. Keep hooks in `hooks.ts`, types, DTOs, and models in `types.ts`, and backend calls and other data-source access in `api.ts`. Place other feature modules directly in the feature folder as individual files.
5. Follow the existing feature boundaries and folder structure. Give each file one clear responsibility.
6. Keep components inside the owning feature by default. Move them to `shared/` when multiple features use them.
