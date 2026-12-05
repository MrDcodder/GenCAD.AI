import { getAuthBackend, getAuthBackendMode } from "../auth/cloud-backend.ts"

export type DeepReadiness = {
  ready: boolean
  backend: "local" | "postgres"
  dependencies: {
    authStore: "healthy" | "failed"
    userData: "healthy" | "failed"
  }
  error?: string
}

export async function getDeepReadiness(): Promise<DeepReadiness> {
  const backend = getAuthBackend()
  const dependencies: DeepReadiness["dependencies"] = {
    authStore: "failed",
    userData: "failed",
  }

  try {
    await backend.initialize()
    dependencies.authStore = "healthy"
    await backend.listUsers()
    dependencies.userData = "healthy"
    return {
      ready: true,
      backend: getAuthBackendMode(),
      dependencies,
    }
  } catch (error) {
    return {
      ready: false,
      backend: getAuthBackendMode(),
      dependencies,
      error: error instanceof Error ? error.message : "Readiness check failed",
    }
  }
}
