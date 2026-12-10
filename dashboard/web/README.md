# Dashboard screens (React)

The dashboard's screens: Vite + React + TypeScript + Tailwind + shadcn/ui.
The Python server in `dashboard/` hands out the compiled files at
http://localhost:8420/app and provides the data at `/api/jobs`.

- `npm install`: download the packages (once, or after `package.json` changes)
- `npm run build`: compile into `dist/`, which the Python server serves
- `npm run dev`: live-reloading version at http://localhost:5173/app/ while
  editing; needs the Python server running too, for the data
