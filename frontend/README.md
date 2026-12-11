# SHELF Frontend

React + Vite + TypeScript + Tailwind CSS frontend for SHELF.

The production build is served by the FastAPI backend at `http://127.0.0.1:8000`.

```powershell
npm install
npm run build     # writes dist/ for the FastAPI server
npm run dev       # http://localhost:5173, proxies /api to port 8000
```

See the root [`README.md`](../README.md) for full launch instructions and architecture.
