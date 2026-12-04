# NexGauge Developer Observatory

Phase 06A establishes the shared desktop visual system and navigation shell. It
uses the owner-approved Observatory board and six screen references in
`assets/` as direction; those reference images remain outside the application
bundle.

## Visual language

- Graphite workspace (`#141615`) with a restrained 24 px technical grid.
- Warm paper surfaces (`#e9dfc9`), ink text (`#25231e`), thin graphite borders,
  and amber selection (`#e8b45b`). Green is reserved for positive evidence or
  connection states.
- Inter Variable for interface text, system Palatino/Georgia for editorial
  headings, and system Cascadia Code/Consolas for technical labels. No new font
  dependency or network asset is required.
- Compact square geometry, clear focus rings, subtle ruled paper texture, and
  small line-art accents. Decorative SVG is labelled or hidden from assistive
  technology. Native Tauri window controls remain untouched.

## Tokens and components

Tokens live in `apps/desktop/src/styles/tokens.css`; base rules are in
`styles/base.css`, shell and component rules in `components/components.css`.
Paper cards, buttons, fields, tables, badges, status, error, empty and loading
states continue to use the existing components from `src/components/`.

The authenticated shell uses a persistent six-item primary sidebar:
Overview, Activity, Projects, Insights, Profile and Settings. The utility bar
shows the active location and the live backend connection status. Existing
integration, skills, assessment, plan and history routes remain mounted and
reachable from the expandable Workspace tools menu; the old route paths remain
valid. First-time onboarding keeps its existing persisted profile and career
direction workflow, now presented as a dossier setup page.

The shell is keyboard navigable, has a skip-to-content link and visible focus
state, uses semantic navigation labels and respects `prefers-reduced-motion`.
Below 720 CSS px, primary navigation becomes horizontally scrollable and
workspace tools remain available in a compact menu. Tauri retains the native
Windows title bar.

The isolated review utility is `npm run design-review`. With the Vite server
started using `VITE_MOCK_API=1`, it captures shell and onboarding at 1280×720,
1440×900, 1920×1080 and the 800×560 minimum Tauri window size. Captures are
written to the operating-system temporary directory, not the repository. This
fixture path is dev-only; the production bundle remains backed by the real API.

## Page composition

The six primary routes use the shared notebook composition while preserving
their API-backed workflows:

- **Overview:** latest immutable findings and limitations, submitted project
  evidence and current active actions. Empty profile/evidence states keep
  setup and generation steps visible.
- **Activity:** public GitHub connection/sync controls and persisted run history
  with partial/failure detail. Repository context is not presented as skill.
- **Projects:** searchable owned project dossiers, bounded repository checks,
  project CRUD and a separate self-declaration editor.
- **Insights:** categorical findings and structured assessment entry, with
  direct access to action progress and historical snapshot comparison.
- **Profile:** persisted identity and education context, career direction,
  contextual-only CGPA, connected public source and evidence counts.
- **Settings:** real account/logout, connection diagnostics, source controls,
  privacy consent, export and account deletion.

The review fixtures include only clearly labelled development sample data and
are imported behind the development build flag. No screen adds unsupported
placement values, activity streaks, coding hours, social/profile fields or
inferred trend metrics. Appearance themes, density settings, notifications and
command palette behavior remain out of scope.
