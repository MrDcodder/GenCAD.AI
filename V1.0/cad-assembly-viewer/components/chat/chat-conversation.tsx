"use client"

import Link from "next/link"
import { useEffect, useRef, useState } from "react"
import { AudioLines, Image, Mic, Send, Square, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Tip } from "@/components/ui/tooltip"
import { cn } from "@/lib/utils"
import { useActiveChatSession } from "./chat-provider"

type SpeechRecognitionResultLike = {
  readonly [index: number]: { readonly transcript: string } | undefined
}

type SpeechRecognitionEventLike = {
  readonly results: ArrayLike<SpeechRecognitionResultLike>
}

type SpeechRecognitionLike = {
  continuous: boolean
  interimResults: boolean
  lang: string
  onresult: ((event: SpeechRecognitionEventLike) => void) | null
  onerror: ((event: unknown) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
  abort: () => void
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionLike

type SpeechWindow = Window & {
  SpeechRecognition?: SpeechRecognitionConstructor
  webkitSpeechRecognition?: SpeechRecognitionConstructor
}

function getSpeechRecognitionConstructor() {
  if (typeof window === "undefined") return null
  const speechWindow = window as SpeechWindow
  return speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition ?? null
}

function ChatMessageList({ variant }: { variant: "full" | "mini" }) {
  const { activeSession, isResponding } = useActiveChatSession()
  const transcriptRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const transcript = transcriptRef.current
    if (transcript) transcript.scrollTop = transcript.scrollHeight
  }, [activeSession.messages, isResponding])

  return (
    <div
      ref={transcriptRef}
      role="log"
      aria-live="polite"
      aria-label="Chat messages"
      className={cn(
        "min-h-0 flex-1 overflow-y-auto",
        variant === "full" ? "p-6" : "h-64",
      )}
    >
      {variant === "full" && (
        <div className="mx-auto mb-8 max-w-2xl text-center">
          <p className="italic text-muted-foreground">
            &ldquo;In the quiet moments between thoughts, we find the echoes of our deepest questions.&rdquo;
          </p>
        </div>
      )}
      <div className={cn("mx-auto space-y-3", variant === "full" && "max-w-2xl")}>
        {activeSession.messages.map((message) => (
          <div
            key={message.id}
            className={cn(
              "flex",
              message.role === "user" ? "justify-end" : "justify-start",
            )}
          >
            <div
              className={cn(
                "max-w-[88%] rounded-2xl border px-3 py-2.5",
                variant === "mini" && "max-w-[95%] px-2.5 py-2 text-[11px]",
                message.role === "user"
                  ? "border-primary/20 bg-primary/10"
                  : "border-border bg-muted",
              )}
            >
              {message.content && <p className={cn("text-sm", variant === "mini" && "text-[11px]")}>{message.content}</p>}
              {message.attachments && message.attachments.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {message.attachments.map((attachment) => (
                    <img
                      key={attachment.id}
                      src={attachment.url}
                      alt={attachment.name}
                      className={cn(
                        "h-16 w-16 rounded border object-cover",
                        variant === "mini" && "h-12 w-12",
                      )}
                    />
                  ))}
                </div>
              )}
              {message.timestamp && (
                <span className="mt-1 block text-[10px] text-muted-foreground">
                  {message.timestamp}
                </span>
              )}
            </div>
          </div>
        ))}
        {isResponding && (
          <p className="text-[11px] text-muted-foreground" role="status">
            Assistant is responding...
          </p>
        )}
      </div>
    </div>
  )
}

function ChatComposer({ variant }: { variant: "full" | "mini" }) {
  const {
    activeSession,
    setDraft,
    addAttachments,
    removeAttachment,
    sendMessage,
  } = useActiveChatSession()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null)
  const [isRecording, setIsRecording] = useState(false)
  const [isRecordingVoiceNote, setIsRecordingVoiceNote] = useState(false)
  const [voiceNoteStatus, setVoiceNoteStatus] = useState("")
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const mediaStreamRef = useRef<MediaStream | null>(null)
  const audioChunksRef = useRef<Blob[]>([])

  useEffect(() => {
    return () => {
      mediaRecorderRef.current?.stop()
      mediaStreamRef.current?.getTracks().forEach((track) => track.stop())
    }
  }, [])

  useEffect(() => {
    const SpeechRecognition = getSpeechRecognitionConstructor()
    if (!SpeechRecognition) return

    const recognition = new SpeechRecognition()
    recognition.continuous = false
    recognition.interimResults = false
    recognition.lang = "en-US"
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript
      if (transcript) setDraft(transcript)
      setIsRecording(false)
    }
    recognition.onerror = () => setIsRecording(false)
    recognition.onend = () => setIsRecording(false)
    recognitionRef.current = recognition

    return () => {
      recognition.onresult = null
      recognition.onerror = null
      recognition.onend = null
      recognition.abort()
      recognitionRef.current = null
    }
  }, [setDraft])

  const canSend =
    activeSession.draft.trim().length > 0 || activeSession.pendingAttachments.length > 0

  const toggleSpeechRecognition = () => {
    const recognition = recognitionRef.current
    if (!recognition) {
      alert("Speech recognition is not supported in this browser")
      return
    }

    if (isRecording) {
      recognition.stop()
      setIsRecording(false)
      return
    }

    recognition.start()
    setIsRecording(true)
  }

  const toggleVoiceNoteRecording = async () => {
    if (isRecordingVoiceNote) {
      mediaRecorderRef.current?.stop()
      return
    }

    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setVoiceNoteStatus("Voice notes are not supported in this browser")
      return
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      mediaStreamRef.current = stream
      audioChunksRef.current = []
      const recorder = new MediaRecorder(stream)
      mediaRecorderRef.current = recorder

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) audioChunksRef.current.push(event.data)
      }
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop())
        setIsRecordingVoiceNote(false)
        const blob = new Blob(audioChunksRef.current, { type: recorder.mimeType || "audio/webm" })
        audioChunksRef.current = []
        if (blob.size === 0) return

        const formData = new FormData()
        formData.append("file", new File([blob], `voice-note-${Date.now()}.webm`, { type: blob.type }))
        setVoiceNoteStatus("Saving voice note...")
        void fetch("/api/user/voice-notes", {
          method: "POST",
          credentials: "include",
          body: formData,
        })
          .then((response) => {
            setVoiceNoteStatus(response.ok ? "Voice note saved" : "Unable to save voice note")
          })
          .catch(() => setVoiceNoteStatus("Unable to save voice note"))
      }

      recorder.start()
      setVoiceNoteStatus("Recording...")
      setIsRecordingVoiceNote(true)
    } catch {
      setVoiceNoteStatus("Microphone access was denied")
    }
  }

  return (
    <form
      className={cn(
        "shrink-0 border-t border-border",
        variant === "full" ? "p-4" : "pt-2.5",
      )}
      onSubmit={(event) => {
        event.preventDefault()
        sendMessage()
      }}
    >
      <div className={cn("mx-auto", variant === "full" && "max-w-2xl")}>
        {activeSession.pendingAttachments.length > 0 && (
          <div className="mb-2 flex flex-wrap gap-1.5">
            {activeSession.pendingAttachments.map((attachment) => (
              <div key={attachment.id} className="relative">
                <img
                  src={attachment.url}
                  alt={attachment.name}
                  className={cn(
                    "h-12 w-12 rounded border object-cover",
                    variant === "mini" && "h-10 w-10",
                  )}
                />
                <Tip label={`Remove ${attachment.name}`} side="left">
                  <Button
                    type="button"
                    variant="destructive"
                    size="icon-xs"
                    className="absolute -right-1.5 -top-1.5"
                    onClick={() => removeAttachment(attachment.id)}
                  >
                    <X />
                  </Button>
                </Tip>
              </div>
            ))}
          </div>
        )}
        <div className="flex items-center gap-1.5">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            multiple
            className="hidden"
            onChange={(event) => {
              addAttachments(Array.from(event.target.files ?? []))
              event.target.value = ""
            }}
          />
          <Tip label="Attach images from your device" side="top">
            <Button
              type="button"
              variant="ghost"
              size={variant === "full" ? "icon" : "icon-sm"}
              onClick={() => fileInputRef.current?.click()}
            >
              <Image />
            </Button>
          </Tip>
          <Tip label={isRecording ? "Stop voice input" : "Dictate with your microphone"} side="top">
            <Button
              type="button"
              variant="ghost"
              size={variant === "full" ? "icon" : "icon-sm"}
              aria-pressed={isRecording}
              className={cn(isRecording && "bg-destructive/15 text-destructive hover:bg-destructive/20")}
              onClick={toggleSpeechRecognition}
            >
              <Mic className={cn(isRecording && "animate-pulse")} />
            </Button>
          </Tip>
          <Tip
            label={
              isRecordingVoiceNote
                ? "Stop and save voice note"
                : "Record a voice note and save it to your account"
            }
            side="top"
          >
            <Button
              type="button"
              variant="ghost"
              size={variant === "full" ? "icon" : "icon-sm"}
              aria-pressed={isRecordingVoiceNote}
              className={cn(isRecordingVoiceNote && "bg-destructive/15 text-destructive hover:bg-destructive/20")}
              onClick={() => void toggleVoiceNoteRecording()}
            >
              {isRecordingVoiceNote ? <Square className="animate-pulse" /> : <AudioLines />}
            </Button>
          </Tip>
          <div
            className={cn(
              "flex min-w-0 flex-1 items-center rounded-full border border-border bg-input px-3",
              variant === "full" ? "min-h-11" : "h-9",
            )}
          >
            <input
              type="text"
              value={activeSession.draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Ask a question..."
              aria-label="Message"
              className={cn(
                "min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground",
                variant === "mini" && "text-xs",
              )}
            />
          </div>
          <Tip label={canSend ? "Send message" : "Type a message to send"} side="left">
            <Button
              type="submit"
              size={variant === "full" ? "icon" : "icon-sm"}
              disabled={!canSend}
            >
              <Send />
            </Button>
          </Tip>
        </div>
        {voiceNoteStatus && (
          <p className="mt-1.5 text-right text-[11px] text-muted-foreground" role="status">
            {voiceNoteStatus}
          </p>
        )}
      </div>
    </form>
  )
}

export function ChatConversation({ variant }: { variant: "full" | "mini" }) {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {variant === "mini" && (
        <div className="mb-2 flex items-center justify-between">
          <span className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
            Active conversation
          </span>
          <Link
            href="/chat"
            className="text-[10px] font-medium text-primary hover:underline"
          >
            Open full chat
          </Link>
        </div>
      )}
      <ChatMessageList variant={variant} />
      <ChatComposer variant={variant} />
    </div>
  )
}
