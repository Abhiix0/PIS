export function origin(value: string, name: string): string;
export function buildCsp(env: Record<string, string | undefined>): string;
export function parseEnvText(
  text: string,
  env: Record<string, string | undefined>,
): Record<string, string | undefined>;
export function loadLocalEnv(
  file?: string,
  env?: Record<string, string | undefined>,
): Record<string, string | undefined>;
