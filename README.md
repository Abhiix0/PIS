# NexGauge

NexGauge is a desktop application for evidence-based career development. It combines self-reported skills, GitHub context, project evidence, and structured assessments into explainable capability findings and recommendations.

Start the local FastAPI and PostgreSQL services from the repository root.

```sh
docker compose -f deploy/docker-compose.yml up --build
```

Open a second terminal in `apps/desktop` with Node.js 22 or newer.

```sh
npm ci
npm run dev
```

The API listens on port 8000 and the Vite development server on port 1420. PostgreSQL is published on port 5436 by default.

- [Architecture](docs/ARCHITECTURE.md)
- [Development and verification](docs/DEVELOPMENT.md)
- [Release gates](docs/RELEASE.md)
- [Product requirements](docs/PRODUCT_SPEC.md)
- [Implementation status](IMPLEMENTATION_PROGRESS.md)
