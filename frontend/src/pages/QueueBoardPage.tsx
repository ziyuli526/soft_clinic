// 候診室叫號看板（公開，不需登入）：給候診室大螢幕使用，今天未結束各診的目前號碼與候診人數。
// 每 5 秒更新；有新叫號時卡片醒目提示，開啟語音後以「叮咚」加語音念出號碼與診間（spec 6.7 第 30 項）。
// 瀏覽器規定語音必須由使用者操作啟動，所以要先按一次「開啟語音叫號」。
import { FullscreenOutlined, SoundOutlined } from "@ant-design/icons";
import { Button, Space, Tooltip } from "antd";
import dayjs from "dayjs";
import { useCallback, useEffect, useRef, useState } from "react";
import { getQueueBoard, getServerNow } from "../services/clinic";
import { SESSION_LABELS, type QueueBoardItem as BoardItem } from "../types/clinic";
import "./QueueBoardPage.css";

const BOARD_POLL_MS = 5_000;

const HIGHLIGHT_MS = 20_000;
const CLOCK_SYNC_MS = 5 * 60 * 1000;
const canSpeak = typeof window !== "undefined" && "speechSynthesis" in window;

const key = (b: BoardItem) => `${b.current_no ?? ""}|${b.called_at ?? ""}`;
const announcement = (b: BoardItem) => `請 ${b.current_no} 號，到${b.department.name}，${b.doctor.name}醫師診間`;

/** 叮咚提示音（Web Audio，不需音檔） */
function chime(ctx: AudioContext) {
  [[660, 0], [523, 0.35]].forEach(([freq, at]) => {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(0.0001, ctx.currentTime + at);
    gain.gain.exponentialRampToValueAtTime(0.4, ctx.currentTime + at + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + at + 0.6);
    osc.connect(gain).connect(ctx.destination);
    osc.start(ctx.currentTime + at);
    osc.stop(ctx.currentTime + at + 0.65);
  });
}

function speak(text: string) {
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "zh-TW";
  u.rate = 0.9;
  const voice = window.speechSynthesis.getVoices().find((v) => v.lang.replace("_", "-") === "zh-TW");
  if (voice) u.voice = voice;
  window.speechSynthesis.speak(u);
}

/** 後端時間（含 fake_now）：載入時與每 5 分鐘對時一次，中間用瀏覽器時鐘推算。第一次對時完成前回 null */
function useServerClock() {
  const offset = useRef<number | null>(null);
  const [now, setNow] = useState<dayjs.Dayjs | null>(null);
  useEffect(() => {
    const sync = () => getServerNow()
      .then((s) => {
        offset.current = dayjs(s).diff(dayjs());
        setNow(dayjs().add(offset.current, "ms"));
      })
      .catch(() => undefined);
    sync();
    const syncTimer = setInterval(sync, CLOCK_SYNC_MS);
    const tick = setInterval(() => {
      if (offset.current !== null) setNow(dayjs().add(offset.current, "ms"));
    }, 1000);
    return () => { clearInterval(syncTimer); clearInterval(tick); };
  }, []);
  return now;
}

export function QueueBoardPage() {
  const now = useServerClock();
  const [items, setItems] = useState<BoardItem[] | null>(null);
  const [offline, setOffline] = useState(false);
  const [voiceOn, setVoiceOn] = useState(false);
  const [highlight, setHighlight] = useState<Record<number, number>>({}); // schedule_id → 提示到期時間
  const prev = useRef<Map<number, string> | null>(null);
  const voiceRef = useRef(false);
  const audio = useRef<AudioContext | null>(null);
  voiceRef.current = voiceOn;

  const announce = useCallback((called: BoardItem[]) => {
    if (!voiceRef.current || !canSpeak) return;
    if (audio.current) chime(audio.current);
    // 叮咚之後再念，每一號念兩次
    setTimeout(() => called.forEach((b) => { speak(announcement(b)); speak(announcement(b)); }), 900);
  }, []);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const res = await getQueueBoard();
        if (!alive) return;
        const before = prev.current;
        const called = before ? res.data.filter((b) => b.current_no !== null && before.get(b.schedule_id) !== key(b)) : [];
        prev.current = new Map(res.data.map((b) => [b.schedule_id, key(b)]));
        setItems(res.data);
        setOffline(false);
        if (called.length) {
          const until = Date.now() + HIGHLIGHT_MS;
          setHighlight((h) => ({ ...h, ...Object.fromEntries(called.map((b) => [b.schedule_id, until])) }));
          announce(called);
        }
      } catch {
        if (alive) setOffline(true); // 看板整天開著：連線中斷只顯示提示，不跳錯誤訊息
      }
    };
    load();
    const timer = setInterval(load, BOARD_POLL_MS);
    return () => { alive = false; clearInterval(timer); };
  }, [announce]);

  const toggleVoice = () => {
    if (voiceOn) {
      window.speechSynthesis.cancel();
      setVoiceOn(false);
      return;
    }
    audio.current ??= new AudioContext();
    void audio.current.resume();
    window.speechSynthesis.getVoices();
    speak("語音叫號已開啟");
    setVoiceOn(true);
  };

  const fullscreen = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void document.documentElement.requestFullscreen();
  };

  const nowMs = Date.now();
  const periods = items ? [...new Set(items.map((b) => b.session_period))] : [];

  return (
    <div className="board">
      <header className="board-header">
        <div>
          <div className="board-title">叫號看板</div>
          <div className="board-sub">{now ? now.format("YYYY-MM-DD dddd") : "\u00a0"}</div>
        </div>
        <div className="board-clock">{now ? now.format("HH:mm:ss") : "--:--:--"}</div>
        <Space>
          {offline && <span className="board-offline">連線中斷，重新連線中…</span>}
          <Tooltip title={canSpeak ? "" : "此瀏覽器不支援語音"}>
            <Button icon={<SoundOutlined />} onClick={toggleVoice} disabled={!canSpeak}
              className={voiceOn ? "board-voice-on" : undefined}>
              {voiceOn ? "語音叫號：開" : "開啟語音叫號"}
            </Button>
          </Tooltip>
          <Button icon={<FullscreenOutlined />} onClick={fullscreen}>全螢幕</Button>
        </Space>
      </header>

      {items === null ? (
        <div className="board-empty">{offline ? "無法連線到伺服器" : "載入中…"}</div>
      ) : items.length === 0 ? (
        <div className="board-empty">今天的門診已全部結束</div>
      ) : (
        periods.map((p) => (
          <section key={p}>
            <h2 className="board-period">{SESSION_LABELS[p]}</h2>
            <div className="board-grid">
              {items.filter((b) => b.session_period === p).map((b) => {
                const hot = (highlight[b.schedule_id] ?? 0) > nowMs;
                return (
                  <div key={b.schedule_id} className={`board-card${hot ? " board-card-hot" : ""}`}>
                    <div className="board-dept">{b.department.name}</div>
                    <div className="board-doctor">{b.doctor.name} 醫師</div>
                    <div className="board-label">目前叫號</div>
                    {b.current_no === null
                      ? <div className="board-no board-no-idle">尚未叫號</div>
                      : <div className="board-no">{b.current_no}</div>}
                    <div className="board-waiting">候診 {b.waiting} 人</div>
                  </div>
                );
              })}
            </div>
          </section>
        ))
      )}
    </div>
  );
}
