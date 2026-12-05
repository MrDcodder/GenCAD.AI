const { app, BrowserWindow, dialog } = require("electron")
const { spawn, spawnSync } = require("node:child_process")
const fs = require("node:fs")
const Module = require("node:module")
const net = require("node:net")
const path = require("node:path")

const LLM_URL = "http://127.0.0.1:8000"
const WEB_HOST = "127.0.0.1"
let backendProcess
let mainWindow

app.setName("GenCAD")
app.setPath("userData", path.join(app.getPath("appData"), "GenCAD"))
const logPath = path.join(app.getPath("userData"), "desktop.log")

function log(message) {
  fs.mkdirSync(path.dirname(logPath), { recursive: true })
  fs.appendFileSync(logPath, `${new Date().toISOString()} ${message}\n`)
}

function delay(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

function getRuntimePaths() {
  if (app.isPackaged) {
    return {
      appRoot: path.join(process.resourcesPath, "app"),
      llmRoot: path.join(process.resourcesPath, "llm"),
    }
  }

  return {
    appRoot: path.resolve(__dirname, "..", ".next", "standalone"),
    llmRoot: path.resolve(__dirname, "..", "..", "..", "Chat Model"),
  }
}

function choosePython() {
  const configured = process.env.GENCAD_PYTHON?.trim()
  if (configured) return { command: configured, prefixArgs: [] }

  const launcher = spawnSync("py", ["-3", "--version"], { windowsHide: true, encoding: "utf8" })
  if (!launcher.error && launcher.status === 0) {
    return { command: "py", prefixArgs: ["-3"] }
  }
  return { command: "python", prefixArgs: [] }
}

async function waitForHealth(url, child, label, timeoutMs = 90_000) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    if (child?.exitCode !== null && child?.exitCode !== undefined) {
      throw new Error(`${label} exited with code ${child.exitCode}.`)
    }
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(1500) })
      if (response.ok) return
    } catch {}
    await delay(500)
  }
  throw new Error(`${label} did not become ready at ${url}.`)
}

async function startBackend(llmRoot, dataRoot) {
  try {
    const response = await fetch(`${LLM_URL}/health`, { signal: AbortSignal.timeout(1000) })
    if (response.ok) return
  } catch {}

  const python = choosePython()
  const modelsDir = process.env.GENCAD_MODEL_DIR || path.join(dataRoot, "models")
  const outputDir = process.env.GENCAD_OUTPUT_DIR || path.join(dataRoot, "generated_models")
  fs.mkdirSync(modelsDir, { recursive: true })
  fs.mkdirSync(outputDir, { recursive: true })
  log(`Starting backend: ${python.command} ${python.prefixArgs.join(" ")} from ${llmRoot}`)

  backendProcess = spawn(
    python.command,
    [...python.prefixArgs, "-m", "uvicorn", "llm_server:app", "--host", "127.0.0.1", "--port", "8000"],
    {
      cwd: llmRoot,
      env: { ...process.env, GENCAD_MODEL_DIR: modelsDir, GENCAD_OUTPUT_DIR: outputDir },
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    },
  )
  backendProcess.stdout.on("data", (chunk) => log(`backend stdout: ${chunk.toString().trim()}`))
  backendProcess.stderr.on("data", (chunk) => log(`backend stderr: ${chunk.toString().trim()}`))
  backendProcess.on("error", (error) => log(`backend process error: ${error.message}`))
  await waitForHealth(`${LLM_URL}/health`, backendProcess, "Local LLM backend")
  log("Local LLM backend is healthy")
}

async function getAvailablePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer()
    server.once("error", reject)
    server.listen(0, WEB_HOST, () => {
      const address = server.address()
      server.close((error) => {
        if (error) reject(error)
        else resolve(address.port)
      })
    })
  })
}

async function startWebServer(appRoot, dataRoot) {
  const serverEntry = path.join(appRoot, "server.js")
  if (!fs.existsSync(serverEntry)) {
    throw new Error(`Packaged web server was not found at ${serverEntry}.`)
  }

  const port = await getAvailablePort()
  log(`Starting standalone Next server from ${appRoot} on ${WEB_HOST}:${port}`)
  process.chdir(appRoot)
  process.env.NODE_ENV = "production"
  process.env.HOSTNAME = WEB_HOST
  process.env.PORT = String(port)
  process.env.CAD_DATA_ROOT = path.join(dataRoot, "data")
  process.env.LLM_API_URL = LLM_URL
  process.env.GENCAD_MODEL_DIR ||= path.join(dataRoot, "models")
  process.env.GENCAD_OUTPUT_DIR ||= path.join(dataRoot, "generated_models")
  process.env.NODE_PATH = [path.join(app.getAppPath(), "node_modules"), process.env.NODE_PATH]
    .filter(Boolean)
    .join(path.delimiter)
  Module._initPaths()
  require(serverEntry)
  const url = `http://${WEB_HOST}:${port}`
  await waitForHealth(`${url}/`, null, "GenCAD desktop server")
  log(`Standalone Next server is healthy at ${url}`)
  return url
}

async function openMainWindow() {
  const paths = getRuntimePaths()
  const dataRoot = path.join(app.getPath("userData"), "runtime")
  fs.mkdirSync(dataRoot, { recursive: true })
  log(`Launching desktop; packaged=${app.isPackaged}; appRoot=${paths.appRoot}; llmRoot=${paths.llmRoot}`)

  await startBackend(paths.llmRoot, dataRoot)
  const appUrl = await startWebServer(paths.appRoot, dataRoot)

  mainWindow = new BrowserWindow({
    width: 1440,
    height: 960,
    minWidth: 960,
    minHeight: 640,
    show: false,
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  })
  mainWindow.once("ready-to-show", () => mainWindow.show())
  await mainWindow.loadURL(appUrl)
}

app.whenReady().then(async () => {
  try {
    await openMainWindow()
  } catch (error) {
    const message = error instanceof Error ? error.stack ?? error.message : String(error)
    log(`Startup failed: ${message}`)
    dialog.showErrorBox("GenCAD could not start", `${message}\n\nDetails: ${logPath}`)
    app.quit()
  }
})

app.on("window-all-closed", () => app.quit())
app.on("before-quit", () => {
  if (backendProcess?.pid && process.platform === "win32") {
    spawnSync("taskkill", ["/PID", String(backendProcess.pid), "/T", "/F"], {
      windowsHide: true,
      stdio: "ignore",
    })
  } else {
    backendProcess?.kill()
  }
})