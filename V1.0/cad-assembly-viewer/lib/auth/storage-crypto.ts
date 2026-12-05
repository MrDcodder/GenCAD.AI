import { spawnSync } from "node:child_process"
import { createCipheriv, createDecipheriv, randomBytes } from "node:crypto"
import { promises as fs } from "node:fs"
import path from "node:path"

const ENCRYPTED_PREFIX = "gencad:aes256gcm:v1:"
const KEY_FILENAME = "storage-key.dpapi"
const KEY_LENGTH = 32
const IV_LENGTH = 12

let keyPromise: Promise<Buffer> | undefined

function runDpapi(script: string, input: string) {
  const result = spawnSync(
    "powershell.exe",
    ["-NoProfile", "-NonInteractive", "-Command", script],
    { input, encoding: "utf8", windowsHide: true, timeout: 15_000 },
  )

  if (result.error || result.status !== 0 || !result.stdout.trim()) {
    throw new Error("Could not access the Windows-protected local storage key.")
  }
  return result.stdout.trim()
}

function protectKey(key: Buffer) {
  const script = [
    "$ErrorActionPreference = 'Stop'",
    "Add-Type -AssemblyName System.Security",
    "$raw = [Console]::In.ReadToEnd().Trim()",
    "$bytes = [Convert]::FromBase64String($raw)",
    "$scope = [System.Security.Cryptography.DataProtectionScope]::CurrentUser",
    "[Console]::Out.Write([Convert]::ToBase64String([System.Security.Cryptography.ProtectedData]::Protect($bytes, $null, $scope)))",
  ].join("; ")
  return runDpapi(script, key.toString("base64"))
}

function unprotectKey(protectedKey: string) {
  const script = [
    "$ErrorActionPreference = 'Stop'",
    "Add-Type -AssemblyName System.Security",
    "$raw = [Console]::In.ReadToEnd().Trim()",
    "$bytes = [Convert]::FromBase64String($raw)",
    "$scope = [System.Security.Cryptography.DataProtectionScope]::CurrentUser",
    "[Console]::Out.Write([Convert]::ToBase64String([System.Security.Cryptography.ProtectedData]::Unprotect($bytes, $null, $scope)))",
  ].join("; ")
  return Buffer.from(runDpapi(script, protectedKey), "base64")
}

async function loadKey(storageDirectory: string) {
  if (process.platform !== "win32") {
    throw new Error("Encrypted local storage requires Windows DPAPI.")
  }

  await fs.mkdir(storageDirectory, { recursive: true })
  const keyPath = path.join(storageDirectory, KEY_FILENAME)
  try {
    const protectedKey = await fs.readFile(keyPath, "utf8")
    const key = unprotectKey(protectedKey)
    if (key.length !== KEY_LENGTH) throw new Error("Invalid local storage key.")
    return key
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error
  }

  const key = randomBytes(KEY_LENGTH)
  const protectedKey = protectKey(key)
  try {
    await fs.writeFile(keyPath, protectedKey, { encoding: "utf8", flag: "wx" })
    return key
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error
    const existing = await fs.readFile(keyPath, "utf8")
    return unprotectKey(existing)
  }
}

export function initializeStorageCrypto(storageDirectory: string) {
  keyPromise ??= loadKey(storageDirectory)
  return keyPromise
}

async function currentKey() {
  if (!keyPromise) throw new Error("Local storage encryption has not been initialized.")
  return keyPromise
}

export function isEncryptedPayload(value: string | Buffer) {
  const text = Buffer.isBuffer(value) ? value.toString("utf8") : value
  return text.startsWith(ENCRYPTED_PREFIX)
}

export async function encryptPayload(value: string) {
  const key = await currentKey()
  const iv = randomBytes(IV_LENGTH)
  const cipher = createCipheriv("aes-256-gcm", key, iv)
  const ciphertext = Buffer.concat([cipher.update(value, "utf8"), cipher.final()])
  const tag = cipher.getAuthTag()
  return `${ENCRYPTED_PREFIX}${iv.toString("base64")}:${tag.toString("base64")}:${ciphertext.toString("base64")}`
}

export async function decryptPayload(value: string) {
  if (!isEncryptedPayload(value)) throw new Error("Unsupported encrypted local data format.")
  const [version, algorithm, revision, ivValue, tagValue, ciphertextValue] = value.split(":")
  if (
    version !== "gencad" ||
    algorithm !== "aes256gcm" ||
    revision !== "v1" ||
    !ivValue ||
    !tagValue ||
    ciphertextValue === undefined
  ) {
    throw new Error("Invalid encrypted local data.")
  }

  const key = await currentKey()
  const decipher = createDecipheriv("aes-256-gcm", key, Buffer.from(ivValue, "base64"))
  decipher.setAuthTag(Buffer.from(tagValue, "base64"))
  return Buffer.concat([
    decipher.update(Buffer.from(ciphertextValue, "base64")),
    decipher.final(),
  ]).toString("utf8")
}

export async function encryptBuffer(value: Buffer) {
  return Buffer.from(await encryptPayload(value.toString("base64")), "utf8")
}

export async function decryptBuffer(value: Buffer) {
  if (!isEncryptedPayload(value)) return value
  return Buffer.from(await decryptPayload(value.toString("utf8")), "base64")
}