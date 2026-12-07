"""Self-contained offline HTML/CSS/JS frontend for the modern WebView2 desktop console."""
from __future__ import annotations

import html as _html

from assistant_config import APP_VERSION

_FAVICON_SVG = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E"
    "%3Crect width='40' height='40' rx='11' fill='%23161B2A'/%3E"
    "%3Cpolygon points='20,5 32,20 20,35 8,20' fill='none' stroke='%23A78BFA' stroke-width='2.4'/%3E"
    "%3Cpolygon points='20,13 26,20 20,27 14,20' fill='%23F5D08A'/%3E"
    "%3C/svg%3E"
)

_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="theme-color" content="#0F1420" />
  <meta name="session-token" content="__TOKEN__" />
  <title>第七史诗 · 行动台</title>
  <link rel="icon" href="__FAVICON__" />
  <style>
    :root {
      --bg-base: #0b0e15;
      --bg-elev: #0f1420;
      --rail: #101522;
      --card: #151b29;
      --card-2: #1a2132;
      --well: #101522;
      --line: rgba(255, 255, 255, 0.08);
      --line-strong: rgba(255, 255, 255, 0.14);
      --ink: #f8fafc;
      --ink-2: #cbd5e1;
      --muted: #8b95b0;
      --dim: #64708c;
      --violet: #7c6cf6;
      --violet-2: #a78bfa;
      --violet-soft: rgba(124, 108, 246, 0.18);
      --gold: #e5b567;
      --amber: #f59e0b;
      --amber-soft: rgba(245, 158, 11, 0.16);
      --mint: #34d399;
      --mint-soft: rgba(16, 185, 129, 0.15);
      --cyan: #38bdf8;
      --coral: #f87171;
      --coral-soft: rgba(248, 113, 113, 0.14);
      --sans: 'Microsoft YaHei UI', 'PingFang SC', 'Segoe UI', system-ui, -apple-system, sans-serif;
      --mono: 'Cascadia Code', 'JetBrains Mono', 'Consolas', monospace;
      --radius: 14px;
    }

    * { box-sizing: border-box; }
    html, body {
      margin: 0; padding: 0; height: 100%; overflow: hidden;
      background:
        radial-gradient(ellipse 55% 45% at 82% 8%, rgba(109, 92, 231, 0.16), transparent 65%),
        radial-gradient(ellipse 40% 35% at 14% 6%, rgba(229, 181, 103, 0.07), transparent 65%),
        radial-gradient(ellipse 45% 40% at 88% 92%, rgba(16, 185, 129, 0.08), transparent 65%),
        linear-gradient(145deg, #0b0e15 0%, #0e121c 55%, #0b0f17 100%);
      color: var(--ink);
      font-family: var(--sans);
      font-size: 13px;
      -webkit-font-smoothing: antialiased;
      user-select: none;
    }

    ::-webkit-scrollbar { width: 7px; height: 7px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: rgba(148, 163, 184, 0.22); border-radius: 99px; }
    ::-webkit-scrollbar-thumb:hover { background: rgba(148, 163, 184, 0.36); }

    .app { display: grid; grid-template-columns: 214px 1fr; height: 100vh; }

    /* Sidebar */
    .rail {
      background: linear-gradient(180deg, #111622 0%, #0d111a 100%);
      border-right: 1px solid var(--line);
      display: flex; flex-direction: column; padding: 18px 12px 14px;
    }
    .brand { display: flex; align-items: center; gap: 11px; padding: 2px 8px 20px; }
    .crest {
      width: 38px; height: 38px; border-radius: 11px; flex-shrink: 0;
      background: #1b2133; border: 1px solid rgba(255,255,255,0.1);
      display: grid; place-items: center;
    }
    .brand-title { font-size: 16px; font-weight: 700; letter-spacing: 0.4px; line-height: 1.15; }
    .brand-sub { font-family: var(--mono); font-size: 9.5px; color: var(--muted); letter-spacing: 1.6px; margin-top: 2px; }

    .nav-group { font-size: 10.5px; font-weight: 600; color: var(--dim); letter-spacing: 0.8px; padding: 6px 10px 6px; }
    .nav-btn {
      position: relative; width: 100%; border: 1px solid transparent; background: transparent;
      color: #b4bdd4; font-family: var(--sans); font-size: 13.5px; font-weight: 500;
      height: 40px; padding: 0 12px 0 14px; border-radius: 10px; margin-bottom: 4px;
      display: flex; align-items: center; gap: 11px; cursor: pointer; text-align: left;
      transition: background 0.15s, color 0.15s, border-color 0.15s;
    }
    .nav-btn:hover:not(:disabled) { background: rgba(255,255,255,0.045); color: var(--ink); }
    .nav-btn:disabled { opacity: 0.42; cursor: not-allowed; }
    .nav-btn.active {
      background: linear-gradient(90deg, rgba(124,108,246,0.24), rgba(124,108,246,0.05));
      border-color: rgba(139,125,255,0.28); color: #fff; font-weight: 600;
    }
    .nav-btn.active::before {
      content: ''; position: absolute; left: 0; top: 9px; bottom: 9px; width: 3.5px;
      border-radius: 2px; background: var(--violet-2);
    }
    .nav-btn.active.live-nav {
      background: linear-gradient(90deg, rgba(16,185,129,0.22), rgba(16,185,129,0.04));
      border-color: rgba(52,211,153,0.3);
    }
    .nav-btn.active.live-nav::before { background: var(--mint); }
    .nav-btn svg { width: 17px; height: 17px; flex-shrink: 0; stroke: currentColor; fill: none; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
    .nav-tag {
      margin-left: auto; font-size: 10px; font-family: var(--mono);
      padding: 2px 7px; border-radius: 99px; background: rgba(255,255,255,0.06); color: var(--muted);
    }
    .nav-btn.active .nav-tag { background: rgba(124,108,246,0.32); color: #ddd6fe; }
    .live-dot { width: 8px; height: 8px; border-radius: 50%; margin-left: auto; background: #475569; }
    .live-dot.on { background: var(--mint); box-shadow: 0 0 0 4px rgba(52,211,153,0.22); animation: pulse 1.8s infinite; }
    .live-dot.warn { background: var(--amber); box-shadow: 0 0 0 4px rgba(245,158,11,0.22); }
    @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.45; } }
    .nav-sep { height: 1px; background: var(--line); margin: 10px 8px 12px; }

    .rail-guard {
      margin-top: auto; padding: 12px; border-radius: 11px;
      background: #151b2a; border: 1px solid var(--line);
    }
    .rail-guard.running { background: #112224; border-color: rgba(52,211,153,0.26); }
    .rail-guard-head { display: flex; align-items: center; gap: 7px; font-size: 11.5px; font-weight: 600; color: var(--ink); margin-bottom: 6px; }
    .rail-guard p { margin: 2px 0; font-size: 10.5px; color: var(--muted); line-height: 1.45; }
    .rail-foot {
      display: flex; align-items: center; gap: 8px; padding: 12px 6px 2px;
      font-size: 11px; color: var(--dim);
    }
    .slot-pill {
      font-family: var(--mono); font-size: 10px; font-weight: 600; color: #a5b4fc;
      background: #1e2538; border: 1px solid var(--line); border-radius: 5px; padding: 1px 6px;
    }

    /* Main Column */
    .main { display: flex; flex-direction: column; min-width: 0; height: 100vh; }

    /* Top Command Bar */
    .topbar {
      height: 58px; flex-shrink: 0; padding: 0 22px;
      background: rgba(15, 20, 32, 0.88); border-bottom: 1px solid var(--line);
      display: flex; align-items: center; justify-content: space-between; gap: 14px;
    }
    .crumb { display: flex; align-items: center; gap: 8px; font-size: 13px; white-space: nowrap; }
    .crumb span { color: var(--muted); }
    .crumb strong { color: var(--ink); font-weight: 600; }

    .target-capsule {
      display: flex; align-items: center; gap: 8px; height: 36px; padding: 4px 5px;
      background: #161c2c; border: 1px solid rgba(255,255,255,0.09); border-radius: 10px;
      max-width: 720px; flex: 1; justify-content: flex-end;
    }
    .target-capsule.live { border-color: rgba(52,211,153,0.3); }
    .cap-select {
      height: 26px; background: #212940; color: var(--ink); border: 1px solid transparent;
      border-radius: 7px; padding: 0 8px; font-family: var(--sans); font-size: 11.5px;
      outline: none; cursor: pointer;
    }
    .cap-select:disabled { opacity: 0.6; cursor: not-allowed; }
    .cap-select.instance { flex: 1; min-width: 170px; background: transparent; font-weight: 600; }
    .cap-select option { background: #151b29; color: #f8fafc; }
    .cap-sep { width: 1px; height: 18px; background: var(--line); flex-shrink: 0; }
    .status-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; margin-left: 4px; background: var(--dim); }
    .status-dot.ok { background: var(--mint); box-shadow: 0 0 0 3.5px rgba(52,211,153,0.2); }
    .status-dot.scan { background: var(--cyan); animation: pulse 1s infinite; }
    .status-dot.warn { background: var(--amber); }
    .exp-pill {
      font-size: 10px; font-weight: 600; padding: 2px 7px; border-radius: 5px;
      background: var(--amber-soft); color: #fcd34d; white-space: nowrap;
    }
    .cap-btn {
      height: 26px; padding: 0 11px; border-radius: 7px; border: 1px solid var(--line);
      background: #242c42; color: #ddd6fe; font-family: var(--sans); font-size: 11.5px; font-weight: 600;
      display: inline-flex; align-items: center; gap: 5px; cursor: pointer; white-space: nowrap;
      transition: background 0.15s;
    }
    .cap-btn:hover:not(:disabled) { background: #2e3854; }
    .cap-btn:disabled { opacity: 0.45; cursor: not-allowed; }
    .cap-btn svg { width: 13px; height: 13px; stroke: currentColor; fill: none; stroke-width: 1.8; }
    .spin svg { animation: spin 0.9s linear infinite; }
    @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }

    /* Workspace Scroll Body */
    .body { flex: 1; overflow-y: auto; padding: 18px 22px 22px; }
    .page-head { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; margin-bottom: 14px; }
    .page-head-left { display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; }
    .page-title { margin: 0; font-size: 21px; font-weight: 700; letter-spacing: 0.2px; }
    .page-sub { color: var(--muted); font-size: 12.5px; }

    .ghost-btn {
      height: 30px; padding: 0 12px; border-radius: 8px; border: 1px solid var(--line);
      background: #181f30; color: var(--ink-2); font-family: var(--sans); font-size: 11.5px; font-weight: 500;
      display: inline-flex; align-items: center; gap: 6px; cursor: pointer; white-space: nowrap;
    }
    .ghost-btn:hover:not(:disabled) { background: #212a40; color: #fff; }
    .ghost-btn:disabled { opacity: 0.45; cursor: not-allowed; }
    .ghost-btn.violet { background: rgba(124,108,246,0.2); border-color: rgba(139,125,255,0.42); color: #ddd6fe; font-weight: 600; }
    .ghost-btn.violet:hover:not(:disabled) { background: rgba(124,108,246,0.3); }

    /* Attention / Warning Banner */
    .attention-banner {
      display: none; align-items: center; justify-content: space-between; gap: 16px;
      padding: 13px 16px; border-radius: var(--radius); margin-bottom: 14px;
      background: linear-gradient(90deg, rgba(245,158,11,0.16), rgba(31,26,23,0.92));
      border: 1px solid rgba(245,158,11,0.45); border-left: 4px solid var(--amber);
    }
    .attention-banner.show { display: flex; }
    .attention-banner.error {
      background: linear-gradient(90deg, rgba(248,113,113,0.15), rgba(34,20,24,0.92));
      border-color: rgba(248,113,113,0.45); border-left-color: var(--coral);
    }
    .att-tag {
      display: inline-block; font-size: 10.5px; font-weight: 700; padding: 2px 8px;
      border-radius: 6px; background: rgba(245,158,11,0.22); color: #fcd34d; margin-right: 8px;
    }
    .attention-banner.error .att-tag { background: rgba(248,113,113,0.22); color: #fca5a5; }
    .att-title { font-size: 13.5px; font-weight: 700; color: #fef3c7; }
    .attention-banner.error .att-title { color: #fee2e2; }
    .att-desc { margin-top: 4px; font-size: 12px; color: #d6c7b2; line-height: 1.5; }
    .att-btn {
      height: 36px; padding: 0 18px; border-radius: 9px; border: none; flex-shrink: 0;
      background: var(--amber); color: #14110f; font-family: var(--sans); font-size: 12.5px; font-weight: 700;
      cursor: pointer; white-space: nowrap;
    }
    .att-btn:hover { filter: brightness(1.08); }

    /* Two-column Workspace */
    .split { display: grid; grid-template-columns: minmax(0, 1fr) 332px; gap: 16px; align-items: start; }
    .col { display: flex; flex-direction: column; gap: 14px; min-width: 0; }

    /* Card */
    .card {
      background: linear-gradient(180deg, #171d2b 0%, #131824 100%);
      border: 1px solid var(--line); border-radius: var(--radius);
      padding: 16px 18px; box-shadow: 0 10px 26px rgba(0, 0, 0, 0.28);
    }
    .dock {
      background: linear-gradient(180deg, #1a2030 0%, #141926 100%);
      border: 1px solid rgba(255,255,255,0.09); border-radius: var(--radius);
      padding: 16px 18px; box-shadow: 0 10px 28px rgba(0, 0, 0, 0.32);
      position: relative; overflow: hidden;
    }
    .dock::before {
      content: ''; position: absolute; left: 0; right: 0; top: 0; height: 3px;
      background: linear-gradient(90deg, #8171ff, #5846d6);
    }
    .card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }
    .card-title-row { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
    .card-title { font-size: 14.5px; font-weight: 700; color: var(--ink); }
    .count-badge {
      font-family: var(--mono); font-size: 10.5px; font-weight: 600; padding: 2px 8px;
      border-radius: 6px; background: var(--violet-soft); color: #c4b5fd;
    }
    .card-hint { font-size: 11px; color: var(--muted); }
    .head-actions { display: flex; align-items: center; gap: 7px; }

    /* Queue Table */
    .q-head {
      display: grid; grid-template-columns: 30px 1.05fr 1.15fr 0.9fr 1.05fr 84px; gap: 8px;
      padding: 6px 10px; border-radius: 7px; background: #0f1420;
      font-size: 11px; font-weight: 600; color: var(--dim); margin-bottom: 7px;
    }
    .q-rows { display: flex; flex-direction: column; gap: 7px; }
    .q-row {
      display: grid; grid-template-columns: 30px 1.05fr 1.15fr 0.9fr 1.05fr 84px; gap: 8px;
      align-items: center; padding: 7px 10px; border-radius: 9px;
      background: #1c2334; border: 1px solid rgba(255,255,255,0.055);
    }
    .q-idx { font-family: var(--mono); font-size: 11.5px; font-weight: 600; color: var(--dim); }
    .field-select, .field-input {
      width: 100%; height: 29px; border-radius: 7px; border: 1px solid var(--line);
      background: #131826; color: var(--ink); font-family: var(--sans); font-size: 12px;
      padding: 0 8px; outline: none;
    }
    .field-select:focus, .field-input:focus { border-color: rgba(139,125,255,0.55); }
    .field-select:disabled, .field-input:disabled { opacity: 0.5; cursor: not-allowed; }
    .field-select option { background: #151b29; color: #f8fafc; }
    .count-wrap { display: flex; align-items: center; gap: 4px; }
    .count-wrap .field-input { font-family: var(--mono); font-weight: 600; text-align: center; }
    .clear-chip {
      height: 29px; padding: 0 7px; border-radius: 7px; border: 1px solid var(--line);
      background: #131826; color: var(--muted); font-family: var(--sans); font-size: 10.5px;
      cursor: pointer; white-space: nowrap; flex-shrink: 0;
    }
    .clear-chip.on {
      background: var(--mint-soft); border-color: rgba(52,211,153,0.45); color: #6ee7b7; font-weight: 600;
    }
    .row-ops { display: flex; align-items: center; gap: 4px; justify-content: flex-end; }
    .icon-btn {
      width: 24px; height: 24px; border-radius: 6px; border: none; background: #252e44;
      color: #94a3b8; display: grid; place-items: center; cursor: pointer; font-size: 11px;
    }
    .icon-btn:hover:not(:disabled) { background: #313d59; color: #fff; }
    .icon-btn.del { background: #2a1f2b; color: #f87171; }
    .icon-btn.del:hover:not(:disabled) { background: #3f242c; }
    .icon-btn:disabled { opacity: 0.35; cursor: not-allowed; }

    .policy-row {
      display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; padding-top: 11px;
      border-top: 1px solid var(--line);
    }
    .chip-toggle {
      display: inline-flex; align-items: center; gap: 7px; height: 29px; padding: 0 11px;
      border-radius: 8px; border: 1px solid var(--line); background: #131825; color: var(--muted);
      font-family: var(--sans); font-size: 11.5px; cursor: pointer; transition: all 0.14s;
    }
    .chip-toggle .dot { width: 7px; height: 7px; border-radius: 50%; background: #475569; }
    .chip-toggle.on { background: rgba(124,108,246,0.16); border-color: rgba(139,125,255,0.42); color: #ddd6fe; font-weight: 600; }
    .chip-toggle.on .dot { background: var(--violet-2); }
    .chip-toggle.on.mint { background: var(--mint-soft); border-color: rgba(52,211,153,0.42); color: #a7f3d0; }
    .chip-toggle.on.mint .dot { background: var(--mint); }
    .chip-toggle:disabled { opacity: 0.5; cursor: not-allowed; }
    .plan-msg { margin-top: 8px; font-size: 11.5px; min-height: 16px; color: var(--mint); }
    .plan-msg.err { color: var(--coral); }

    /* Daily Toggles Grid */
    .toggle-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
    .toggle-card {
      display: flex; align-items: center; justify-content: space-between; gap: 10px;
      padding: 10px 13px; border-radius: 10px; background: #131825;
      border: 1px solid rgba(255,255,255,0.06); cursor: pointer; text-align: left;
      transition: all 0.14s;
    }
    .toggle-card:hover:not(.disabled) { border-color: rgba(255,255,255,0.14); }
    .toggle-card.on { background: #1c2336; border-color: rgba(139,125,255,0.34); }
    .toggle-card.on.gold { border-color: rgba(229,181,103,0.42); }
    .toggle-card.disabled { opacity: 0.55; cursor: not-allowed; }
    .t-title { font-size: 12.5px; font-weight: 600; color: var(--ink-2); }
    .toggle-card.on .t-title { color: #fff; }
    .toggle-card.on.gold .t-title { color: #fef3c7; }
    .t-desc { font-size: 10.5px; color: var(--dim); margin-top: 2px; line-height: 1.35; }
    .toggle-card.on .t-desc { color: #94a3b8; }

    .switch {
      width: 36px; height: 20px; border-radius: 99px; background: #252e42;
      position: relative; flex-shrink: 0; transition: background 0.15s;
    }
    .switch::after {
      content: ''; position: absolute; left: 3px; top: 3px; width: 14px; height: 14px;
      border-radius: 50%; background: #64708c; transition: transform 0.15s, background 0.15s;
    }
    .toggle-card.on .switch { background: var(--violet); }
    .toggle-card.on .switch::after { transform: translateX(16px); background: #fff; }
    .toggle-card.on.gold .switch { background: var(--gold); }
    .toggle-card.on.gold .switch::after { background: #141926; }

    .npc-bar {
      display: flex; align-items: center; flex-wrap: wrap; gap: 10px;
      margin-top: 10px; padding: 9px 13px; border-radius: 10px;
      background: #101522; border: 1px solid rgba(255,255,255,0.06);
    }
    .npc-label { font-size: 11.5px; font-weight: 600; color: var(--gold); }

    /* Right Action Dock */
    .dock-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
    .state-pill {
      display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px;
      border-radius: 99px; font-size: 11px; font-weight: 600;
      background: rgba(148,163,184,0.14); color: var(--ink-2);
    }
    .state-pill.ready { background: var(--mint-soft); color: #6ee7b7; border: 1px solid rgba(52,211,153,0.3); }
    .state-pill.warn { background: var(--amber-soft); color: #fcd34d; border: 1px solid rgba(245,158,11,0.35); }
    .state-pill.err { background: var(--coral-soft); color: #fca5a5; border: 1px solid rgba(248,113,113,0.35); }

    .quote-box {
      padding: 13px 14px; border-radius: 12px; background: #111623;
      border: 1px solid rgba(255,255,255,0.06); margin-bottom: 10px;
    }
    .quote-kicker { font-size: 11px; color: var(--muted); }
    .quote-big { font-size: 22px; font-weight: 700; color: var(--ink); margin: 5px 0 4px; }
    .quote-sub { font-size: 11px; color: var(--dim); line-height: 1.45; }

    .metric-pair { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 12px; }
    .metric-tile {
      padding: 11px 13px; border-radius: 11px; background: #1e213a;
      border: 1px solid rgba(139,125,255,0.28);
    }
    .metric-tile.mint { background: #122726; border-color: rgba(52,211,153,0.28); }
    .metric-tile .k { font-size: 11px; color: #c4b5fd; }
    .metric-tile.mint .k { color: #6ee7b7; }
    .metric-tile .v { font-family: var(--mono); font-size: 20px; font-weight: 700; margin-top: 4px; color: #fff; }

    .check-box {
      padding: 11px 13px; border-radius: 11px; background: #111623;
      border: 1px solid rgba(255,255,255,0.06); margin-bottom: 12px;
    }
    .check-title { font-size: 11.5px; font-weight: 600; color: var(--ink-2); margin-bottom: 7px; }
    .check-item { display: flex; align-items: flex-start; gap: 8px; font-size: 11px; color: #94a3b8; margin-bottom: 5px; line-height: 1.45; }
    .check-item:last-child { margin-bottom: 0; }
    .check-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--mint); margin-top: 5px; flex-shrink: 0; }
    .check-dot.violet { background: var(--violet-2); }
    .check-dot.amber { background: var(--amber); }

    .live-box { margin-bottom: 14px; }
    .live-top { display: flex; justify-content: space-between; font-size: 11px; color: var(--dim); margin-bottom: 4px; }
    .live-title { font-size: 13.5px; font-weight: 700; margin-bottom: 4px; }
    .live-detail { font-size: 11.5px; color: var(--muted); line-height: 1.48; min-height: 34px; }
    .prog-track { height: 4px; border-radius: 99px; background: #232b3e; overflow: hidden; margin-top: 8px; }
    .prog-bar { height: 100%; width: 0%; background: linear-gradient(90deg, var(--violet), var(--cyan)); border-radius: 99px; }
    .prog-bar.moving { width: 42%; animation: slide 1.5s ease-in-out infinite; }
    @keyframes slide { 0% { transform: translateX(-110%); } 100% { transform: translateX(260%); } }

    .cta-primary {
      width: 100%; height: 46px; border-radius: 12px; border: 1px solid rgba(255,255,255,0.2);
      background: linear-gradient(135deg, #8171ff 0%, #6c5ce7 55%, #5846d6 100%);
      color: #fff; font-family: var(--sans); font-size: 14.5px; font-weight: 700; letter-spacing: 0.4px;
      display: inline-flex; align-items: center; justify-content: center; gap: 8px;
      cursor: pointer; box-shadow: 0 8px 20px rgba(91, 76, 226, 0.4); transition: filter 0.15s, transform 0.1s;
    }
    .cta-primary:hover:not(:disabled) { filter: brightness(1.08); }
    .cta-primary:active:not(:disabled) { transform: translateY(1px); }
    .cta-primary:disabled { opacity: 0.46; cursor: not-allowed; box-shadow: none; }
    .cta-primary.attention { background: linear-gradient(135deg, #f59e0b, #d97706); color: #14110f; box-shadow: 0 8px 20px rgba(245, 158, 11, 0.35); }

    .cta-sub-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 9px; }
    .cta-sub {
      height: 36px; border-radius: 10px; border: 1px solid var(--line); background: #181f30;
      color: var(--ink-2); font-family: var(--sans); font-size: 12.5px; font-weight: 600; cursor: pointer;
    }
    .cta-sub:hover:not(:disabled) { background: #232c44; color: #fff; }
    .cta-sub.pause:not(:disabled) { background: #2b241a; border-color: rgba(251,191,36,0.42); color: #fde68a; }
    .cta-sub.stop:not(:disabled) { background: #2d1b22; border-color: rgba(248,113,113,0.42); color: #fca5a5; }
    .cta-sub:disabled { opacity: 0.4; cursor: not-allowed; }

    /* Pipeline Stepper */
    .pipeline {
      margin-top: 14px; display: flex; align-items: center; gap: 10px;
      padding: 12px 16px; border-radius: var(--radius);
      background: linear-gradient(180deg, #171d2b 0%, #131824 100%);
      border: 1px solid var(--line);
    }
    .pipe-label { font-size: 12px; font-weight: 700; color: var(--ink-2); white-space: nowrap; margin-right: 4px; }
    .pipe-steps { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 9px; flex: 1; }
    .pipe-step {
      display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 10px;
      background: #131825; border: 1px solid rgba(255,255,255,0.06); min-width: 0;
    }
    .pipe-step.active { background: #202542; border-color: rgba(139,125,255,0.48); }
    .pipe-step.done { background: #122423; border-color: rgba(52,211,153,0.35); }
    .pipe-num {
      width: 20px; height: 20px; border-radius: 50%; flex-shrink: 0; display: grid; place-items: center;
      font-family: var(--mono); font-size: 10px; font-weight: 700; background: #232b3e; color: var(--muted);
    }
    .pipe-step.active .pipe-num { background: var(--violet); color: #fff; }
    .pipe-step.done .pipe-num { background: var(--mint); color: #0f172a; }
    .pipe-text { font-size: 11.5px; color: #94a3b8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .pipe-step.active .pipe-text { color: #fff; font-weight: 600; }
    .pipe-step.done .pipe-text { color: #a7f3d0; }

    /* Monitor View */
    .hero-card { position: relative; overflow: hidden; margin-bottom: 14px; }
    .hero-top-line { position: absolute; left: 0; top: 0; height: 3px; width: 100%; background: #232b3e; }
    .hero-top-line.live { background: linear-gradient(90deg, var(--mint), var(--cyan), var(--violet-2)); }
    .hero-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; margin-bottom: 12px; }
    .kpi-grid { display: grid; grid-template-columns: 1.35fr 1fr 1fr; gap: 10px; }
    .kpi-card { padding: 10px 14px; border-radius: 10px; background: #111623; border: 1px solid rgba(255,255,255,0.06); }
    .kpi-card .k { font-size: 10.5px; color: var(--dim); }
    .kpi-card .v { font-size: 14.5px; font-weight: 700; margin-top: 3px; color: var(--ink); }
    .kpi-card .v.mint { color: #6ee7b7; font-family: var(--mono); }
    .kpi-card .v.violet { color: #c4b5fd; font-family: var(--mono); }

    .monitor-split { display: grid; grid-template-columns: 1.45fr 1fr; gap: 14px; align-items: start; }
    .preview-frame {
      aspect-ratio: 16 / 9; width: 100%; border-radius: 10px; overflow: hidden;
      background: linear-gradient(180deg, #12182b 0%, #0d1220 100%);
      border: 1px solid rgba(255,255,255,0.09); display: grid; place-items: center; position: relative;
    }
    .preview-frame img { width: 100%; height: 100%; object-fit: contain; display: block; }
    .preview-empty { text-align: center; color: var(--muted); padding: 20px; }
    .preview-empty strong { display: block; color: var(--ink-2); margin-bottom: 4px; font-size: 13px; }
    .guard-strip { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 10px; }
    .guard-pill {
      display: flex; align-items: center; gap: 7px; padding: 8px 10px; border-radius: 8px;
      background: #111623; border: 1px solid rgba(255,255,255,0.06); font-size: 11px; color: var(--ink-2);
    }

    .filter-pills { display: flex; gap: 4px; }
    .f-pill {
      padding: 3px 9px; border-radius: 6px; border: none; background: #131825; color: var(--muted);
      font-family: var(--sans); font-size: 10.5px; cursor: pointer;
    }
    .f-pill.on { background: rgba(124,108,246,0.28); color: #ddd6fe; font-weight: 600; }
    .timeline { display: flex; flex-direction: column; gap: 8px; max-height: 368px; overflow-y: auto; padding-right: 4px; }
    .event-row {
      display: flex; gap: 10px; align-items: flex-start; padding: 9px 11px; border-radius: 9px;
      background: #111623; border: 1px solid rgba(255,255,255,0.05);
    }
    .event-row.warn { background: #1c1917; border-color: rgba(245,158,11,0.22); }
    .event-row.error { background: #22161b; border-color: rgba(248,113,113,0.28); }
    .ev-dot { width: 7px; height: 7px; border-radius: 50%; margin-top: 5px; flex-shrink: 0; background: var(--cyan); }
    .ev-dot.ok { background: var(--mint); }
    .ev-dot.warn { background: var(--amber); }
    .ev-dot.error { background: var(--coral); }
    .ev-time { font-family: var(--mono); font-size: 10px; color: var(--dim); }
    .ev-text { font-size: 11.5px; color: var(--ink-2); line-height: 1.45; margin-top: 2px; word-break: break-word; }

    /* More Tasks Matrix */
    .sec-title { font-size: 12px; font-weight: 700; color: #94a3b8; margin: 2px 0 10px; }
    .sec-title.exp { color: #fbbf24; margin-top: 16px; }
    .task-grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 11px; }
    .task-grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 11px; }
    .task-card {
      padding: 14px; border-radius: 13px; background: linear-gradient(180deg, #171d2b 0%, #131824 100%);
      border: 1px solid var(--line); cursor: pointer; text-align: left; transition: all 0.14s;
    }
    .task-card:hover:not(.disabled) { border-color: rgba(139,125,255,0.4); transform: translateY(-1px); }
    .task-card.selected { background: #1d223b; border: 1.5px solid #8b7dff; box-shadow: 0 8px 22px rgba(91,76,226,0.22); }
    .task-card.disabled { opacity: 0.55; cursor: not-allowed; }
    .tc-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
    .tc-badge { font-size: 10px; font-weight: 600; padding: 2px 8px; border-radius: 6px; background: var(--mint-soft); color: #6ee7b7; }
    .tc-badge.exp { background: var(--amber-soft); color: #fcd34d; }
    .tc-badge.sel { background: var(--violet); color: #fff; margin-right: 5px; }
    .tc-name { font-size: 14.5px; font-weight: 700; color: #fff; margin-bottom: 5px; }
    .tc-desc { font-size: 11.5px; color: var(--muted); line-height: 1.48; }

    /* Stepper Input */
    .stepper-box {
      padding: 13px 14px; border-radius: 12px; background: #111623;
      border: 1px solid rgba(139,125,255,0.3); margin-bottom: 12px;
    }
    .stepper-row { display: flex; align-items: center; gap: 8px; margin-top: 8px; }
    .step-btn {
      width: 34px; height: 34px; border-radius: 8px; border: 1px solid var(--line);
      background: #222b42; color: #fff; font-family: var(--mono); font-size: 16px; font-weight: 700; cursor: pointer;
    }
    .step-btn:hover:not(:disabled) { background: #2d3856; }
    .step-val {
      flex: 1; height: 34px; border-radius: 8px; border: 1px solid var(--line);
      background: #182032; color: #fff; font-family: var(--mono); font-size: 16px; font-weight: 700;
      text-align: center; outline: none;
    }
    .preset-row { display: flex; gap: 6px; margin-top: 8px; flex-wrap: wrap; }
    .preset-chip {
      padding: 3px 9px; border-radius: 6px; border: 1px solid var(--line); background: #181f30;
      color: var(--muted); font-size: 11px; cursor: pointer;
    }
    .preset-chip:hover { color: #fff; border-color: rgba(139,125,255,0.45); }

    /* Profile Card */
    .profile-card {
      margin-top: 14px; padding: 14px 16px; border-radius: 13px;
      background: #131826; border: 1px solid var(--line);
    }
    .profile-row { display: flex; align-items: center; gap: 12px; margin-top: 10px; flex-wrap: wrap; }
    .mono-path { font-family: var(--mono); font-size: 11px; color: var(--dim); word-break: break-all; }

    /* Modal */
    .modal-backdrop {
      position: fixed; inset: 0; background: rgba(6, 9, 16, 0.72); backdrop-filter: blur(4px);
      display: none; place-items: center; z-index: 40; padding: 20px;
    }
    .modal-backdrop.open { display: grid; }
    .modal {
      width: min(740px, 100%); max-height: 82vh; display: flex; flex-direction: column;
      background: #141a28; border: 1px solid var(--line-strong); border-radius: 16px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55); overflow: hidden;
    }
    .modal.small { width: min(460px, 100%); }
    .modal-head {
      padding: 16px 20px; border-bottom: 1px solid var(--line);
      display: flex; align-items: center; justify-content: space-between;
    }
    .modal-head h3 { margin: 0; font-size: 16px; }
    .modal-body { padding: 16px 20px; overflow-y: auto; }
    .modal-foot { padding: 12px 20px; border-top: 1px solid var(--line); display: flex; justify-content: flex-end; gap: 8px; }
    table.hist { width: 100%; border-collapse: collapse; font-size: 12px; }
    table.hist th { text-align: left; color: var(--dim); font-weight: 600; padding: 8px 10px; border-bottom: 1px solid var(--line); }
    table.hist td { padding: 9px 10px; border-bottom: 1px solid rgba(255,255,255,0.04); color: var(--ink-2); }
    table.hist td.mono { font-family: var(--mono); }

    /* Toast */
    .toast {
      position: fixed; right: 20px; bottom: 20px; z-index: 60;
      padding: 10px 15px; border-radius: 10px; background: #1e2538;
      border: 1px solid rgba(139,125,255,0.45); color: #fff; font-size: 12.5px;
      box-shadow: 0 12px 30px rgba(0,0,0,0.45); opacity: 0; pointer-events: none;
      transform: translateY(8px); transition: all 0.2s;
    }
    .toast.show { opacity: 1; transform: translateY(0); }
    .toast.err { border-color: rgba(248,113,113,0.55); background: #2c1a20; color: #fecaca; }

    .hidden { display: none !important; }
    @media (max-width: 1020px) {
      .split, .monitor-split { grid-template-columns: 1fr; }
      .task-grid-3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .pipe-steps { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
  </style>
</head>
<body>
  <div class="app">
    <!-- SIDEBAR -->
    <aside class="rail">
      <div class="brand">
        <div class="crest">
          <svg width="26" height="26" viewBox="0 0 38 38">
            <defs>
              <linearGradient id="cg" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stop-color="#F5D08A"/><stop offset="55%" stop-color="#A78BFA"/><stop offset="100%" stop-color="#6C5CE7"/>
              </linearGradient>
            </defs>
            <circle cx="19" cy="19" r="14" fill="none" stroke="url(#cg)" stroke-width="1.3" stroke-opacity="0.5"/>
            <polygon points="19,4 30,19 19,34 8,19" fill="none" stroke="url(#cg)" stroke-width="2" stroke-linejoin="round"/>
            <polygon points="19,12 25,19 19,26 13,19" fill="url(#cg)"/>
          </svg>
        </div>
        <div>
          <div class="brand-title">行动台</div>
          <div class="brand-sub">EPIC SEVEN</div>
        </div>
      </div>

      <div class="nav-group">核心托管</div>
      <button class="nav-btn" data-nav="daily">
        <svg viewBox="0 0 18 18"><rect x="1.5" y="3" width="15" height="13" rx="2.5"/><line x1="5.5" y1="1.5" x2="5.5" y2="4.5"/><line x1="12.5" y1="1.5" x2="12.5" y2="4.5"/><path d="M5.5 10.5 L8 13 L12.5 8"/></svg>
        <span>每日任务</span>
        <span class="nav-tag" id="navDailyTag">日常</span>
      </button>
      <button class="nav-btn" data-nav="farm">
        <svg viewBox="0 0 18 18"><path d="M14 2 L16 4 L7 13 L4 14 L5 11 Z"/><path d="M2 16 L6 12"/><path d="M11 5 L13 7"/></svg>
        <span>刷取副本</span>
      </button>
      <button class="nav-btn" data-nav="secret_shop">
        <svg viewBox="0 0 18 18"><polygon points="9,1.5 16,6.5 13,16 5,16 2,6.5"/><line x1="9" y1="1.5" x2="9" y2="16" stroke-opacity="0.45"/></svg>
        <span>刷商店</span>
        <span class="nav-tag">书签</span>
      </button>

      <div class="nav-sep"></div>
      <div class="nav-group">推进与监控</div>
      <button class="nav-btn" data-nav="monitor">
        <svg viewBox="0 0 18 18"><polyline points="1,10 5,10 7.5,3 11,15 13.5,10 17,10"/></svg>
        <span>执行实况</span>
        <span class="live-dot" id="navLiveDot"></span>
      </button>
      <button class="nav-btn" data-nav="more">
        <svg viewBox="0 0 18 18"><rect x="1.5" y="1.5" width="6" height="6" rx="1.5"/><rect x="10.5" y="1.5" width="6" height="6" rx="1.5"/><rect x="1.5" y="10.5" width="6" height="6" rx="1.5"/><rect x="10.5" y="10.5" width="6" height="6" rx="1.5"/></svg>
        <span>更多任务</span>
        <span class="nav-tag">7项</span>
      </button>

      <div class="rail-guard" id="railGuard">
        <div class="rail-guard-head">
          <span class="status-dot ok" id="railGuardDot" style="margin:0"></span>
          <span id="railGuardTitle">本地安全守卫</span>
        </div>
        <p id="railGuardLine1">不读账号 · 零云端上传</p>
        <p id="railGuardLine2">后台运行 · 不抢鼠标焦点</p>
      </div>

      <div class="rail-foot">
        <span class="slot-pill" id="slotBadge">#1</span>
        <span>本地工作台</span>
        <span style="margin-left:auto;font-family:var(--mono)" id="verBadge">v__APP_VERSION__</span>
      </div>
    </aside>

    <!-- MAIN -->
    <main class="main">
      <header class="topbar">
        <div class="crumb">
          <span>工作台</span><span>/</span><strong id="crumbTitle">每日任务</strong>
        </div>
        <div class="target-capsule" id="targetCapsule">
          <select class="cap-select" id="clientSelect" title="筛选游戏客户端"></select>
          <div class="cap-sep"></div>
          <span class="status-dot" id="connDot"></span>
          <select class="cap-select instance" id="targetSelect" title="选择已检测到的游戏窗口"></select>
          <span class="exp-pill hidden" id="pcExpBadge">实验性</span>
          <div class="cap-sep"></div>
          <button class="cap-btn" id="refreshBtn">
            <svg viewBox="0 0 16 16"><path d="M13 5 A5.5 5.5 0 1 0 13.5 9.5"/><polyline points="13,1.8 13,5.5 9.2,5.5"/></svg>
            <span>刷新</span>
          </button>
        </div>
      </header>

      <div class="body">
        <!-- Global Attention / Error Banner -->
        <div class="attention-banner" id="attentionBanner">
          <div>
            <div><span class="att-tag" id="attTag">等待处理</span><span class="att-title" id="attTitle"></span></div>
            <div class="att-desc" id="attDesc"></div>
          </div>
          <button class="att-btn hidden" id="attContinueBtn">处理后继续</button>
        </div>

        <!-- VIEW: DAILY / FARM -->
        <section id="viewPlan" class="hidden">
          <div class="page-head">
            <div class="page-head-left">
              <h1 class="page-title" id="planHeading">每日任务工作台</h1>
              <span class="page-sub" id="planSub">按顺序清日常、买体力、托管副本并领奖</span>
            </div>
            <button class="ghost-btn" id="openHistoryBtn1">任务用时记录</button>
          </div>

          <div class="split">
            <div class="col">
              <!-- Queue Card -->
              <div class="card">
                <div class="card-head">
                  <div class="card-title-row">
                    <span class="card-title">副本执行队列</span>
                    <span class="count-badge" id="queueCountBadge">1 项</span>
                    <span class="card-hint">紧急任务合计最多 5 场 · 普通副本支持「清空体力」</span>
                  </div>
                  <div class="head-actions">
                    <button class="ghost-btn" id="savePlanBtn">保存计划</button>
                    <button class="ghost-btn violet" id="addRowBtn">＋ 添加一行</button>
                  </div>
                </div>
                <div class="q-head">
                  <span>#</span><span>用途分类</span><span>副本目标</span><span>难度</span><span>场次策略</span><span style="text-align:right">排序</span>
                </div>
                <div class="q-rows" id="queueRows"></div>
                <div class="policy-row" id="farmPolicyRow"></div>
                <div class="plan-msg" id="planMsg"></div>
              </div>

              <!-- Daily Toggles Card -->
              <div class="card" id="dailyOptionsCard">
                <div class="card-head">
                  <div class="card-title-row">
                    <span class="card-title">每日联办项目</span>
                    <span class="card-hint" style="color:var(--mint)">签到 · 商店 · 骑士团 · 圣域 · 指南 · 活动</span>
                  </div>
                  <span class="card-hint">缺币自动跳过，不会卡住后续项目</span>
                </div>
                <div class="toggle-grid" id="dailyToggleGrid"></div>
                <div class="npc-bar">
                  <span class="npc-label">NPC 配置</span>
                  <span style="color:var(--muted);font-size:11.5px">目标场数</span>
                  <select class="cap-select" id="npcTargetSelect" style="width:82px">
                    <option value="清票">清票</option>
                    <option value="5">5 场</option>
                    <option value="10">10 场</option>
                    <option value="15">15 场</option>
                    <option value="20">20 场</option>
                  </select>
                  <button class="chip-toggle" id="npcFriendChip"><span class="dot"></span><span>缺票时用友情点换 5 张（每天限一次）</span></button>
                  <button class="chip-toggle" id="npcWeeklyChip"><span class="dot"></span><span>每周结算自动选神秘奖牌</span></button>
                </div>
              </div>
            </div>

            <!-- Right Sticky Dock (Shared structure for Plan) -->
            <div class="dock" id="planDock">
              <div class="dock-head">
                <span class="card-title">本次托管预算</span>
                <span class="state-pill" id="dockStatePill">等待连接</span>
              </div>
              <div class="quote-box">
                <div class="quote-kicker">游戏内预计耗时</div>
                <div class="quote-big" id="budgetTime">开打后同步游戏预计耗时</div>
                <div class="quote-sub" id="estimateLine">尚无历史用时，跑完一次后会自动统计。</div>
              </div>
              <div class="metric-pair">
                <div class="metric-tile"><div class="k">预计行动力</div><div class="v" id="budgetEnergy">—</div></div>
                <div class="metric-tile mint"><div class="k">预计生命之叶</div><div class="v" id="budgetLeaf">—</div></div>
              </div>
              <div class="check-box">
                <div class="check-title">启动前核验</div>
                <div class="check-item"><span class="check-dot" id="chkConnDot"></span><span id="chkConnText">正在检测游戏窗口…</span></div>
                <div class="check-item"><span class="check-dot violet"></span><span id="preflightLine">开打前会自动核对剩余场次与当前体力。</span></div>
                <div class="check-item"><span class="check-dot amber"></span><span>遇容量满、战败或未知弹窗自动暂停，绝不乱花钻</span></div>
              </div>
              <div class="live-box">
                <div class="live-top"><span>当前状态</span><span style="font-family:var(--mono)" id="dockElapsed">00:00</span></div>
                <div class="live-title" id="dockActTitle">未启动 · 等待开始</div>
                <div class="live-detail" id="dockActDetail"></div>
                <div class="prog-track"><div class="prog-bar" id="dockProgBar"></div></div>
              </div>
              <button class="cta-primary" id="startBtn1">开始每日任务</button>
              <div class="cta-sub-row">
                <button class="cta-sub pause" id="pauseBtn1">暂停</button>
                <button class="cta-sub stop" id="stopBtn1">安全停止</button>
              </div>
            </div>
          </div>

          <div class="pipeline" id="pipelineCard">
            <span class="pipe-label">执行顺序</span>
            <div class="pipe-steps" id="pipeSteps"></div>
          </div>
        </section>

        <!-- VIEW: SECRET SHOP -->
        <section id="viewSecret" class="hidden">
          <div class="page-head">
            <div class="page-head-left">
              <h1 class="page-title">刷商店（书签统计）</h1>
              <span class="page-sub">自动滚动检查货架，只统计圣约书签与神秘书签，绝不擅自购买或充值</span>
            </div>
            <button class="ghost-btn" id="openHistoryBtn2">任务用时记录</button>
          </div>
          <div class="split">
            <div class="col">
              <div class="card">
                <div class="card-head">
                  <div class="card-title-row">
                    <span class="card-title">刷新计划设置</span>
                    <span class="count-badge">只统计 · 不买书签</span>
                  </div>
                </div>
                <div class="stepper-box">
                  <div style="display:flex;justify-content:space-between;align-items:center">
                    <strong style="font-size:13px">计划刷新次数</strong>
                    <span style="font-size:11.5px;color:var(--gold)" id="secretGemPreview">0 次 = 只看当前页（消耗 0 天空石）</span>
                  </div>
                  <div class="stepper-row">
                    <button class="step-btn" id="secretMinus">−</button>
                    <input class="step-val" id="secretInput" type="number" min="0" max="999999" value="0" />
                    <button class="step-btn" id="secretPlus">+</button>
                  </div>
                  <div class="preset-row">
                    <button class="preset-chip" data-secret="0">0（仅看当前页）</button>
                    <button class="preset-chip" data-secret="10">10 次（30 石）</button>
                    <button class="preset-chip" data-secret="50">50 次（150 石）</button>
                    <button class="preset-chip" data-secret="100">100 次（300 石）</button>
                  </div>
                </div>
                <div class="check-box" style="margin-bottom:0">
                  <div class="check-title">安全守卫说明</div>
                  <div class="check-item"><span class="check-dot"></span><span>填 0 只完整滚动检查当前货架，不花任何天空石</span></div>
                  <div class="check-item"><span class="check-dot violet"></span><span>填大于 0 时，启动后会先弹窗展示天空石总预算，得到你点确认才会刷新</span></div>
                  <div class="check-item"><span class="check-dot amber"></span><span>只统计圣约书签和神秘书签，绝不自动购买书签或触发充值</span></div>
                </div>
              </div>
            </div>
            <div class="dock">
              <div class="dock-head">
                <span class="card-title">运行控制</span>
                <span class="state-pill" id="secretStatePill">等待连接</span>
              </div>
              <div class="check-box">
                <div class="check-title">当前通道</div>
                <div class="check-item"><span class="check-dot"></span><span id="secretChannelNote"></span></div>
              </div>
              <div class="live-box">
                <div class="live-top"><span>当前状态</span><span style="font-family:var(--mono)" id="secretElapsed">00:00</span></div>
                <div class="live-title" id="secretActTitle">未启动</div>
                <div class="live-detail" id="secretActDetail"></div>
                <div class="prog-track"><div class="prog-bar" id="secretProgBar"></div></div>
              </div>
              <button class="cta-primary" id="startBtn2">开始扫描书签</button>
              <div class="cta-sub-row">
                <button class="cta-sub pause" id="pauseBtn2">暂停</button>
                <button class="cta-sub stop" id="stopBtn2">安全停止</button>
              </div>
            </div>
          </div>
        </section>

        <!-- VIEW: LIVE MONITOR -->
        <section id="viewMonitor" class="hidden">
          <div class="card hero-card">
            <div class="hero-top-line" id="heroTopLine"></div>
            <div class="hero-head">
              <div>
                <div style="display:flex;align-items:center;gap:10px">
                  <span class="status-dot" id="heroDot" style="margin:0;width:10px;height:10px"></span>
                  <h2 style="margin:0;font-size:16.5px" id="heroTitle">未启动 · 等待开始</h2>
                </div>
                <div style="margin-top:6px;font-size:12px;color:var(--muted)" id="heroStatus"></div>
              </div>
              <div class="head-actions">
                <button class="ghost-btn" id="openHistoryBtn3">任务用时记录</button>
                <button class="cta-sub pause" id="pauseBtn3" style="padding:0 16px;height:32px">暂停</button>
                <button class="cta-sub stop" id="stopBtn3" style="padding:0 16px;height:32px">安全停止</button>
              </div>
            </div>
            <div class="kpi-grid">
              <div class="kpi-card"><div class="k">当前画面 / 环节</div><div class="v" id="kpiScene">—</div></div>
              <div class="kpi-card"><div class="k" id="kpiWinsLabel">已完成场次</div><div class="v mint" id="kpiWins">0</div></div>
              <div class="kpi-card"><div class="k">本次运行时长</div><div class="v violet" id="kpiElapsed">00:00</div></div>
            </div>
          </div>

          <div class="monitor-split">
            <div class="card">
              <div class="card-head">
                <div class="card-title-row">
                  <span class="card-title">游戏实时画面</span>
                  <span class="count-badge" style="background:var(--mint-soft);color:#6ee7b7">仅本机 · 不上传</span>
                </div>
                <span class="card-hint" style="font-family:var(--mono)" id="previewMeta">0.25s 采样周期</span>
              </div>
              <div class="preview-frame" id="previewFrame">
                <div class="preview-empty" id="previewEmpty">
                  <strong>尚未开始任务</strong>
                  <span>启动后这里会实时显示游戏画面（仅本机展示，不上传网络）</span>
                </div>
                <img id="previewImg" class="hidden" alt="游戏实时画面" />
              </div>
              <div class="guard-strip">
                <div class="guard-pill"><span class="check-dot" style="margin:0"></span><span>窗口与几何守卫</span></div>
                <div class="guard-pill"><span class="check-dot violet" style="margin:0"></span><span>鼠标悬停不暂停</span></div>
                <div class="guard-pill"><span class="check-dot" style="margin:0"></span><span id="monitorChannelShort">后台安全通道</span></div>
              </div>
            </div>

            <div class="card">
              <div class="card-head">
                <span class="card-title">执行事件与日志</span>
                <div class="filter-pills">
                  <button class="f-pill on" data-filter="all">全部</button>
                  <button class="f-pill" data-filter="ok">核实</button>
                  <button class="f-pill" data-filter="warn">警告</button>
                </div>
              </div>
              <div class="timeline" id="logTimeline"></div>
            </div>
          </div>
        </section>

        <!-- VIEW: MORE TASKS -->
        <section id="viewMore" class="hidden">
          <div class="page-head">
            <div class="page-head-left">
              <h1 class="page-title">更多任务中心</h1>
              <span class="page-sub">直接点选卡片查看专属参数与测试范围，不再藏在长下拉框里</span>
            </div>
            <button class="ghost-btn" id="openHistoryBtn4">任务用时记录</button>
          </div>
          <div class="split">
            <div>
              <div class="sec-title">常规推进任务（不设次数上限）</div>
              <div class="task-grid-3" id="regularTaskGrid"></div>
              <div class="sec-title exp">实验性专项任务（按实机验收边界透明标注）</div>
              <div class="task-grid-2" id="expTaskGrid"></div>
              <div class="profile-card" id="profileCard">
                <strong style="font-size:13.5px">本机进度与历史记录保护</strong>
                <div style="font-size:11.5px;color:var(--muted);margin-top:5px;line-height:1.5">
                  本工具不读取任何账号或服务器信息。如果你切换了有历史记录的账号，请先关联对应的原进度目录（含 state.json），绝不会清空或覆盖原有记录。
                </div>
                <div class="profile-row">
                  <button class="ghost-btn violet" id="importProfileBtn">使用原进度目录…</button>
                  <span class="mono-path" id="profilePathText">首次启动将自动建立本机进度</span>
                </div>
              </div>
            </div>

            <div class="dock">
              <div class="dock-head">
                <span class="tc-badge" id="moreDockBadge">持续推进</span>
                <span class="state-pill" id="moreStatePill">等待连接</span>
              </div>
              <h2 style="margin:0 0 4px;font-size:17.5px" id="moreDockTitle">推进剧情关卡</h2>
              <div style="font-size:11.5px;color:var(--muted);margin-bottom:12px" id="moreDockPolicy"></div>

              <div class="stepper-box hidden" id="moreParamBox">
                <div style="display:flex;justify-content:space-between;align-items:center">
                  <strong style="font-size:12.5px" id="moreParamLabel">数量</strong>
                  <span style="font-size:10.5px;color:var(--dim)">本次显式目标</span>
                </div>
                <div class="stepper-row">
                  <button class="step-btn" id="moreParamMinus">−</button>
                  <input class="step-val" id="moreParamInput" type="number" min="1" max="999999" />
                  <button class="step-btn" id="moreParamPlus">+</button>
                </div>
                <div style="font-size:10.5px;color:var(--muted);margin-top:6px" id="moreParamHint"></div>
              </div>

              <div class="check-box">
                <div class="check-title">安全守卫与说明</div>
                <div id="moreGuardList"></div>
              </div>
              <div class="check-box">
                <div class="check-title">当前通道说明</div>
                <div class="check-item"><span class="check-dot"></span><span id="moreChannelNote"></span></div>
              </div>
              <div class="live-box">
                <div class="live-top"><span>运行状态</span><span style="font-family:var(--mono)" id="moreElapsed">00:00</span></div>
                <div class="live-title" id="moreActTitle">未启动</div>
                <div class="live-detail" id="moreActDetail"></div>
                <div class="prog-track"><div class="prog-bar" id="moreProgBar"></div></div>
              </div>
              <button class="cta-primary" id="startBtn3">开始推进</button>
              <div class="cta-sub-row">
                <button class="cta-sub pause" id="pauseBtn4">暂停</button>
                <button class="cta-sub stop" id="stopBtn4">安全停止</button>
              </div>
            </div>
          </div>
        </section>
      </div>
    </main>
  </div>

  <!-- MODAL: TIMING HISTORY -->
  <div class="modal-backdrop" id="historyModal">
    <div class="modal">
      <div class="modal-head">
        <h3>最近任务用时记录（仅本机）</h3>
        <button class="ghost-btn" id="closeHistoryBtn">关闭</button>
      </div>
      <div class="modal-body">
        <div style="font-size:12px;color:var(--muted);margin-bottom:12px" id="historyNote"></div>
        <table class="hist">
          <thead>
            <tr><th>开始时间</th><th>任务 / 环节</th><th>结果</th><th>实际耗时</th><th>含暂停总耗时</th></tr>
          </thead>
          <tbody id="historyBody"></tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- MODAL: SECRET SHOP BUDGET CONFIRMATION -->
  <div class="modal-backdrop" id="budgetModal">
    <div class="modal small">
      <div class="modal-head">
        <h3>确认刷商店天空石预算</h3>
      </div>
      <div class="modal-body">
        <div style="font-size:13px;line-height:1.65;color:var(--ink-2)" id="budgetConfirmText"></div>
      </div>
      <div class="modal-foot">
        <button class="ghost-btn" id="cancelBudgetBtn">先不刷新</button>
        <button class="att-btn" id="confirmBudgetBtn">确认预算并开始刷新</button>
      </div>
    </div>
  </div>

  <div class="toast" id="toast"></div>

  <script>
    const TOKEN = document.querySelector('meta[name="session-token"]').content;
    const $ = id => document.getElementById(id);

    let S = null;           // Latest server state snapshot
    let activePage = null;  // 'daily' | 'farm' | 'secret_shop' | 'monitor' | 'more'
    let planDraft = null;   // Local editable copy of daily_plan
    let planDirty = false;
    let logFilter = 'all';
    let lastPreviewStamp = null;
    let estTimer = null;

    function toast(msg, err = false) {
      const el = $('toast');
      el.textContent = msg;
      el.className = 'toast show' + (err ? ' err' : '');
      clearTimeout(toast._t);
      toast._t = setTimeout(() => el.classList.remove('show'), 3200);
    }

    async function api(path, body = null) {
      const opts = { headers: { 'X-Session-Token': TOKEN } };
      if (body !== null) {
        opts.method = 'POST';
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
      }
      const res = await fetch(path, opts);
      const data = await res.json();
      if (!res.ok || data.error) throw new Error(data.error || '请求失败');
      return data;
    }

    function deepCopy(x) { return JSON.parse(JSON.stringify(x)); }

    function queueEstimate() {
      if (!planDraft || S.task !== 'daily') return;
      clearTimeout(estTimer);
      estTimer = setTimeout(async () => {
        try {
          const r = await api('/api/plan/estimate', { plan: planDraft });
          $('estimateLine').textContent = r.title + (r.detail ? ' · ' + r.detail : '');
        } catch (_) {}
      }, 150);
    }

    function catDotColor(cat) {
      if (cat === '讨伐') return '#f87171';
      if (cat === '紧急任务') return '#fbbf24';
      if (cat === '精灵祭坛') return '#a78bfa';
      return '#38bdf8';
    }

    function renderQueue() {
      if (!S || !planDraft) return;
      const cat = S.daily_catalog;
      const locked = S.alive;
      const rows = planDraft.rows || [];
      $('queueCountBadge').textContent = `${rows.length} 项`;
      $('addRowBtn').disabled = locked;
      $('savePlanBtn').disabled = locked;

      const wrap = $('queueRows');
      wrap.innerHTML = '';
      rows.forEach((row, idx) => {
        const div = document.createElement('div');
        div.className = 'q-row';
        const info = cat.categories[row.category] || { kinds: [row.kind], levels: [row.level] };
        const isUrgent = row.category === cat.urgent;
        const canClear = !isUrgent && row.category !== '异界之隙' && row.level !== '异界';
        const isClear = Boolean(row.clear_energy) && canClear;
        const managedCounts = (cat.managed_count_rules || []).find(rule =>
          rule.category===row.category && rule.kind===row.kind && rule.level===row.level)?.counts;

        const catOpts = Object.keys(cat.categories).map(c => `<option value="${c}" ${c===row.category?'selected':''}>${c}</option>`).join('');
        const kindOpts = info.kinds.map(k => `<option value="${k}" ${k===row.kind?'selected':''}>${k}</option>`).join('');
        const lvlOpts = info.levels.map(l => `<option value="${l}" ${l===row.level?'selected':''}>${l}</option>`).join('');

        let countHtml = '';
        if (isUrgent) {
          const opts = Array.from({length: cat.urgent_limit}, (_, i) => i + 1)
            .map(n => `<option value="${n}" ${Number(row.count)===n?'selected':''}>${n} 场</option>`).join('');
          countHtml = `<select class="field-select q-count-sel" ${locked?'disabled':''}>${opts}</select>`;
        } else if (managedCounts) {
          const valid = managedCounts.includes(Number(row.count));
          const opts = managedCounts.map(n => `<option value="${n}" ${!isClear&&Number(row.count)===n?'selected':''}>${n} 场</option>`).join('');
          const prompt = isClear ? '<option value="" selected>清空体力</option>' : !valid
            ? '<option value="" disabled selected>请选择场次</option>' : '';
          countHtml = `<div class="count-wrap">
            <select class="field-select q-count-sel" aria-label="飞龙托管场次（每档 4 场）" ${locked||isClear?'disabled':''}>${prompt}${opts}</select>
            <button class="clear-chip ${isClear?'on':''}" ${locked?'disabled':''} title="切换清空体力">清体</button>
          </div>`;
        } else {
          countHtml = `
            <div class="count-wrap">
              ${isClear
                ? `<input class="field-input" value="清空体力" disabled style="color:#6ee7b7;border-color:rgba(52,211,153,0.4)" />`
                : `<input class="field-input q-count-in" type="number" min="1" max="999999" value="${row.count}" ${locked?'disabled':''} />`}
              ${canClear ? `<button class="clear-chip ${isClear?'on':''}" ${locked?'disabled':''} title="切换清空体力">清体</button>` : ''}
            </div>`;
        }

        div.innerHTML = `
          <span class="q-idx">${String(idx+1).padStart(2,'0')}</span>
          <select class="field-select q-cat" style="border-left:3px solid ${catDotColor(row.category)}" ${locked?'disabled':''}>${catOpts}</select>
          <select class="field-select q-kind" ${(locked || info.kinds.length===1)?'disabled':''}>${kindOpts}</select>
          <select class="field-select q-lvl" ${locked?'disabled':''}>${lvlOpts}</select>
          <div>${countHtml}</div>
          <div class="row-ops">
            <button class="icon-btn q-up" ${locked || idx===0?'disabled':''} title="上移">↑</button>
            <button class="icon-btn q-dn" ${locked || idx===rows.length-1?'disabled':''} title="下移">↓</button>
            <button class="icon-btn del q-del" ${locked || rows.length<=1?'disabled':''} title="删除">×</button>
          </div>`;

        div.querySelector('.q-cat').onchange = e => {
          const nc = e.target.value;
          const ni = cat.categories[nc];
          row.category = nc; row.kind = ni.kinds[0]; row.level = ni.levels[0];
          if (nc === cat.urgent) { row.clear_energy = false; row.count = Math.min(cat.urgent_limit, Math.max(1, Number(row.count)||1)); }
          else if (nc === '异界之隙') { row.clear_energy = false; }
          planDirty = true; renderQueue(); queueEstimate();
        };
        div.querySelector('.q-kind').onchange = e => { row.kind = e.target.value; planDirty = true; renderQueue(); queueEstimate(); };
        div.querySelector('.q-lvl').onchange = e => {
          row.level = e.target.value;
          if (row.level === '异界') row.clear_energy = false;
          planDirty = true; renderQueue(); queueEstimate();
        };
        const selCnt = div.querySelector('.q-count-sel');
        if (selCnt) selCnt.onchange = e => { row.count = Number(e.target.value); planDirty = true; queueEstimate(); };
        const inCnt = div.querySelector('.q-count-in');
        if (inCnt) inCnt.oninput = e => { row.count = e.target.value; planDirty = true; queueEstimate(); };
        const clrBtn = div.querySelector('.clear-chip');
        if (clrBtn) clrBtn.onclick = () => { row.clear_energy = !row.clear_energy; if (!row.clear_energy && (!row.count || row.count==='清空体力')) row.count = 1; planDirty = true; renderQueue(); queueEstimate(); };
        div.querySelector('.q-up').onclick = () => { [rows[idx-1], rows[idx]] = [rows[idx], rows[idx-1]]; planDirty = true; renderQueue(); queueEstimate(); };
        div.querySelector('.q-dn').onclick = () => { [rows[idx+1], rows[idx]] = [rows[idx], rows[idx+1]]; planDirty = true; renderQueue(); queueEstimate(); };
        div.querySelector('.q-del').onclick = () => { rows.splice(idx, 1); planDirty = true; renderQueue(); queueEstimate(); };
        wrap.appendChild(div);
      });

      // Farm policy chips
      const prow = $('farmPolicyRow');
      prow.innerHTML = '';
      cat.farm_toggles.forEach((t, i) => {
        const b = document.createElement('button');
        const on = Boolean(planDraft[t.key]);
        b.className = 'chip-toggle' + (on ? (i === 0 ? ' on mint' : ' on') : '');
        b.disabled = locked;
        b.innerHTML = `<span class="dot"></span><span>${t.title}</span>`;
        b.onclick = () => { planDraft[t.key] = !planDraft[t.key]; planDirty = true; renderQueue(); queueEstimate(); };
        prow.appendChild(b);
      });

      // Daily toggles
      const dgrid = $('dailyToggleGrid');
      dgrid.innerHTML = '';
      cat.daily_toggles.forEach(t => {
        const on = Boolean(planDraft[t.key]);
        const el = document.createElement('button');
        el.className = 'toggle-card' + (on ? ' on' : '') + (t.key === 'npc' ? ' gold' : '') + (locked ? ' disabled' : '');
        el.disabled = locked;
        el.innerHTML = `<div><div class="t-title">${t.title}</div><div class="t-desc">${t.desc}</div></div><span class="switch"></span>`;
        el.onclick = () => { planDraft[t.key] = !planDraft[t.key]; planDirty = true; renderQueue(); queueEstimate(); };
        dgrid.appendChild(el);
      });

      const npcSel = $('npcTargetSelect');
      npcSel.value = planDraft.npc_target ? String(planDraft.npc_target) : '清票';
      npcSel.disabled = locked;
      const nf = $('npcFriendChip');
      nf.className = 'chip-toggle' + (planDraft.npc_friend ? ' on' : '');
      nf.disabled = locked;
      const nw = $('npcWeeklyChip');
      nw.className = 'chip-toggle' + (planDraft.npc_weekly === 'mystic' ? ' on' : '');
      nw.disabled = locked;
    }

    function renderMoreTasks() {
      const reg = $('regularTaskGrid');
      const exp = $('expTaskGrid');
      reg.innerHTML = ''; exp.innerHTML = '';
      Object.values(S.tasks).forEach(t => {
        if (t.group === 'core') return;
        const selected = S.task === t.code;
        const card = document.createElement('button');
        card.className = 'task-card' + (selected ? ' selected' : '') + (S.alive ? ' disabled' : '');
        card.disabled = S.alive;
        card.innerHTML = `
          <div class="tc-top">
            <span class="tc-badge ${t.experimental?'exp':''}">${t.badge}</span>
            ${selected ? '<span class="tc-badge sel">已选中</span>' : ''}
          </div>
          <div class="tc-name">${t.name}</div>
          <div class="tc-desc">${t.subtitle}</div>`;
        card.onclick = async () => {
          try { await api('/api/task', { task: t.code }); }
          catch (err) { toast(err.message, true); }
        };
        (t.experimental ? exp : reg).appendChild(card);
      });

      const cur = S.tasks[S.task] || S.tasks.mainline;
      $('moreDockBadge').textContent = cur.badge;
      $('moreDockBadge').className = 'tc-badge' + (cur.experimental ? ' exp' : '');
      $('moreDockTitle').textContent = cur.name;
      $('moreDockPolicy').textContent = cur.policy;
      $('moreGuardList').innerHTML = cur.guards.map(g =>
        `<div class="check-item"><span class="check-dot ${cur.experimental?'amber':'violet'}"></span><span>${g}</span></div>`
      ).join('');
      $('moreChannelNote').textContent = S.channel_note;

      const pbox = $('moreParamBox');
      if (cur.param) {
        pbox.classList.remove('hidden');
        $('moreParamLabel').textContent = cur.param.label;
        $('moreParamHint').textContent = cur.param.hint;
        const inp = $('moreParamInput');
        inp.min = cur.param.min; inp.max = cur.param.max;
        if (document.activeElement !== inp) inp.value = S.params[cur.param.key] ?? '';
        inp.disabled = S.alive;
        $('moreParamMinus').disabled = S.alive;
        $('moreParamPlus').disabled = S.alive;
      } else {
        pbox.classList.add('hidden');
      }

      $('profileCard').classList.toggle('hidden', S.task === 'mainline');
      $('importProfileBtn').disabled = S.alive;
      $('profilePathText').textContent = S.data_dir ? ('当前目录：' + S.data_dir) : '首次启动将自动建立本机进度';
    }

    function renderMonitor() {
      const alive = S.alive;
      $('heroTopLine').className = 'hero-top-line' + (alive ? ' live' : '');
      $('heroDot').className = 'status-dot' + (S.mode==='attention'?' warn':alive?' ok':'');
      $('heroTitle').textContent = S.activity.title;
      $('heroStatus').textContent = S.status;
      $('kpiScene').textContent = S.scene || '—';
      $('kpiWinsLabel').textContent = (S.tasks[S.task] && S.tasks[S.task].wins_label) || '已完成';
      $('kpiWins').textContent = S.wins;
      $('kpiElapsed').textContent = S.elapsed;
      $('monitorChannelShort').textContent = S.target_info ? (S.target_info.client==='mumu'?'MuMu ADB 后台':'PC 后台消息') : '等待绑定实例';

      if (S.preview_stamp && S.preview_stamp !== lastPreviewStamp) {
        lastPreviewStamp = S.preview_stamp;
        $('previewImg').src = `/api/preview.png?token=${encodeURIComponent(TOKEN)}&ts=${S.preview_stamp}`;
        $('previewImg').classList.remove('hidden');
        $('previewEmpty').classList.add('hidden');
      } else if (!S.preview_stamp) {
        $('previewImg').classList.add('hidden');
        $('previewEmpty').classList.remove('hidden');
      }

      const tl = $('logTimeline');
      const items = (S.logs || []).slice().reverse().filter(item => {
        if (logFilter === 'ok') return item.level === 'ok';
        if (logFilter === 'warn') return item.level === 'warn' || item.level === 'error';
        return true;
      });
      if (!items.length) {
        tl.innerHTML = '<div style="text-align:center;color:var(--dim);padding:34px 12px;font-size:12px">暂无匹配的执行事件</div>';
      } else {
        tl.innerHTML = items.map(e => `
          <div class="event-row ${e.level}">
            <span class="ev-dot ${e.level}"></span>
            <div style="min-width:0">
              <div class="ev-time">${e.time}</div>
              <div class="ev-text">${e.text.replace(/</g,'&lt;')}</div>
            </div>
          </div>`).join('');
      }
    }

    function renderAll() {
      if (!S) return;
      if (!planDraft || (!planDirty && !S.alive)) planDraft = deepCopy(S.daily_plan);
      if (!activePage) {
        activePage = ['daily', 'farm', 'secret_shop'].includes(S.task) ? S.task : 'more';
      }

      document.title = `${S.activity.title.split(' · ')[0]} | 第七史诗 · 行动台 #${S.slot}`;
      $('slotBadge').textContent = '#' + S.slot;
      $('verBadge').textContent = 'v' + S.version;

      // Nav active & lock
      document.querySelectorAll('.nav-btn').forEach(btn => {
        const key = btn.dataset.nav;
        const isActive = key === activePage;
        btn.classList.toggle('active', isActive);
        btn.classList.toggle('live-nav', key === 'monitor' && S.alive);
        btn.disabled = S.alive && key !== 'monitor' && key !== activePage;
      });
      $('navLiveDot').className = 'live-dot' + (S.mode === 'attention' ? ' warn' : S.alive ? ' on' : '');

      // Rail guard card
      const rg = $('railGuard');
      rg.classList.toggle('running', S.alive);
      if (S.alive) {
        $('railGuardTitle').textContent = '运行中 · 0.25s 采样';
        $('railGuardLine1').textContent = S.activity.meta;
        $('railGuardLine2').textContent = `本次耗时 ${S.elapsed} · 证据自动落盘`;
      } else {
        $('railGuardTitle').textContent = '本地安全守卫';
        $('railGuardLine1').textContent = '不读账号 · 零云端上传';
        $('railGuardLine2').textContent = '后台运行 · 不抢鼠标焦点';
      }

      // Topbar capsule
      const cSel = $('clientSelect');
      if (!cSel.options.length) {
        cSel.innerHTML = S.clients.map(c => `<option value="${c.code}">${c.label}</option>`).join('');
      }
      cSel.value = S.client;
      cSel.disabled = S.alive || S.scanning;

      const tSel = $('targetSelect');
      const labels = S.target_labels.length ? S.target_labels : [S.target_display];
      tSel.innerHTML = labels.map(l => `<option value="${l.replace(/"/g,'&quot;')}">${l}</option>`).join('');
      tSel.value = S.target_display;
      tSel.disabled = S.alive || S.scanning || !S.target_labels.length;

      $('refreshBtn').disabled = S.alive || S.scanning;
      $('refreshBtn').classList.toggle('spin', S.scanning);
      $('targetCapsule').classList.toggle('live', S.alive);
      $('connDot').className = 'status-dot ' + (S.scanning ? 'scan' : S.target_ready ? 'ok' : 'warn');
      $('pcExpBadge').classList.toggle('hidden', !(S.target_info && S.target_info.experimental));

      const crumbMap = { daily: '每日任务', farm: '刷取副本', secret_shop: '刷商店', monitor: '执行实况', more: '更多任务 / ' + (S.tasks[S.task]?.short || '') };
      $('crumbTitle').textContent = crumbMap[activePage] || '工作台';

      // Global Attention Banner
      const ban = $('attentionBanner');
      const showAtt = S.mode === 'attention' || S.mode === 'blocked' || Boolean(S.warning);
      ban.classList.toggle('show', showAtt);
      ban.classList.toggle('error', S.mode === 'blocked');
      if (showAtt) {
        $('attTag').textContent = S.mode === 'attention' ? '需要你处理' : S.mode === 'blocked' ? '已暂停保护' : '提示';
        $('attTitle').textContent = S.activity.title;
        $('attDesc').textContent = S.warning || S.status;
        const cb = $('attContinueBtn');
        cb.classList.toggle('hidden', !(S.alive && S.mode === 'attention'));
        cb.textContent = S.attention_code === 'secret_refresh_budget' ? '确认刷新预算' : '处理后继续';
      }

      // Show active section
      $('viewPlan').classList.toggle('hidden', !(activePage === 'daily' || activePage === 'farm'));
      $('viewSecret').classList.toggle('hidden', activePage !== 'secret_shop');
      $('viewMonitor').classList.toggle('hidden', activePage !== 'monitor');
      $('viewMore').classList.toggle('hidden', activePage !== 'more');

      // Shared dock values
      const pillClass = 'state-pill ' + (S.mode==='blocked'?'err':S.mode==='attention'?'warn':S.target_ready?'ready':'');
      const pillText = S.alive ? (S.mode==='attention'?'等待处理':'运行中') : S.scanning ? '搜索中' : S.target_ready ? '已就绪' : '未绑定';
      ['dockStatePill','secretStatePill','moreStatePill'].forEach(id => { $(id).className = pillClass; $(id).textContent = pillText; });
      ['dockElapsed','secretElapsed','moreElapsed'].forEach(id => $(id).textContent = S.elapsed);
      ['dockActTitle','secretActTitle','moreActTitle'].forEach(id => { $(id).textContent = S.activity.title; $(id).style.color = S.activity.color; });
      ['dockActDetail','secretActDetail','moreActDetail'].forEach(id => $(id).textContent = S.status);
      ['dockProgBar','secretProgBar','moreProgBar'].forEach(id => $(id).className = 'prog-bar' + (S.activity.moving ? ' moving' : ''));

      const btn = S.buttons;
      ['startBtn1','startBtn2','startBtn3'].forEach(id => {
        const b = $(id);
        b.textContent = btn.start_label;
        b.disabled = !btn.can_start;
        b.classList.toggle('attention', S.alive && S.mode === 'attention');
      });
      ['pauseBtn1','pauseBtn2','pauseBtn3','pauseBtn4'].forEach(id => $(id).disabled = !btn.can_pause);
      ['stopBtn1','stopBtn2','stopBtn3','stopBtn4'].forEach(id => $(id).disabled = !btn.can_stop);

      // Plan View specifics
      if (activePage === 'daily' || activePage === 'farm') {
        const isDaily = activePage === 'daily';
        $('planHeading').textContent = isDaily ? '每日任务工作台' : '刷取副本工作台';
        $('planSub').textContent = S.tasks[activePage].subtitle;
        $('dailyOptionsCard').classList.toggle('hidden', !isDaily);
        $('pipelineCard').classList.toggle('hidden', !isDaily);
        $('budgetTime').textContent = S.budget.time;
        $('budgetEnergy').textContent = S.budget.energy + (S.budget.energy === '—' || S.budget.existing ? '' : ' 点');
        $('budgetLeaf').textContent = S.budget.leaf + (S.budget.leaf === '—' || S.budget.existing ? '' : ' 片');
        $('estimateLine').textContent = isDaily ? (S.estimate.title + (S.estimate.detail ? ' · ' + S.estimate.detail : '')) : '游戏内预计耗时会在开打后自动同步。';
        $('chkConnDot').className = 'check-dot' + (S.target_ready ? '' : ' amber');
        $('chkConnText').textContent = S.target_info ? `已绑定 ${S.target_info.label}（${S.target_info.detail}）` : S.target_display;
        $('preflightLine').textContent = S.preflight_status;
        if (S.plan_error && !$('planMsg').textContent) { $('planMsg').textContent = S.plan_error; $('planMsg').className = 'plan-msg err'; }
        renderQueue();

        // Pipeline steps
        $('pipeSteps').innerHTML = S.phases.map((name, i) => {
          const st = S.daily_phase === i ? 'active' : (S.daily_phase !== null && i < S.daily_phase ? 'done' : '');
          return `<div class="pipe-step ${st}"><span class="pipe-num">${st==='done'?'✓':String(i+1).padStart(2,'0')}</span><span class="pipe-text">${name}</span></div>`;
        }).join('');
      }

      if (activePage === 'secret_shop') {
        const inp = $('secretInput');
        if (document.activeElement !== inp) inp.value = S.params.secret_refreshes ?? '0';
        inp.disabled = S.alive; $('secretMinus').disabled = S.alive; $('secretPlus').disabled = S.alive;
        updateSecretPreview();
        $('secretChannelNote').textContent = S.channel_note;
      }

      if (activePage === 'monitor') renderMonitor();
      if (activePage === 'more') renderMoreTasks();
    }

    function updateSecretPreview() {
      const n = Math.max(0, parseInt($('secretInput').value || '0', 10) || 0);
      $('secretGemPreview').textContent = n === 0
        ? '0 次 = 只看当前页（消耗 0 天空石）'
        : `预计 ${n} 次刷新 ≈ ${n * 3} 天空石（启动后会再次弹窗确认）`;
    }

    // Event bindings
    document.querySelectorAll('.nav-btn').forEach(btn => {
      btn.onclick = async () => {
        const key = btn.dataset.nav;
        activePage = key;
        if (['daily', 'farm', 'secret_shop'].includes(key) && S && S.task !== key && !S.alive) {
          try { await api('/api/task', { task: key }); } catch (e) { toast(e.message, true); }
        } else if (key === 'more' && S && ['daily', 'farm', 'secret_shop'].includes(S.task) && !S.alive) {
          try { await api('/api/task', { task: 'mainline' }); } catch (e) { toast(e.message, true); }
        }
        renderAll();
      };
    });

    $('clientSelect').onchange = async e => {
      try { await api('/api/client', { client: e.target.value }); } catch (err) { toast(err.message, true); }
    };
    $('targetSelect').onchange = async e => {
      try { await api('/api/target', { label: e.target.value }); } catch (err) { toast(err.message, true); }
    };
    $('refreshBtn').onclick = async () => {
      try { await api('/api/scan', {}); } catch (err) { toast(err.message, true); }
    };

    $('addRowBtn').onclick = () => {
      if (!planDraft || S.alive) return;
      planDraft.rows.push(deepCopy(S.daily_catalog.default_row));
      planDirty = true; renderQueue(); queueEstimate();
    };
    $('savePlanBtn').onclick = async () => {
      try {
        const r = await api('/api/plan/save', { plan: planDraft });
        planDirty = false;
        $('planMsg').textContent = r.message; $('planMsg').className = 'plan-msg';
        toast('计划已保存');
      } catch (err) {
        $('planMsg').textContent = err.message; $('planMsg').className = 'plan-msg err';
        toast(err.message, true);
      }
    };
    $('npcTargetSelect').onchange = e => {
      planDraft.npc_target = e.target.value === '清票' ? 0 : Number(e.target.value);
      planDirty = true; queueEstimate();
    };
    $('npcFriendChip').onclick = () => { planDraft.npc_friend = !planDraft.npc_friend; planDirty = true; renderQueue(); queueEstimate(); };
    $('npcWeeklyChip').onclick = () => { planDraft.npc_weekly = planDraft.npc_weekly === 'mystic' ? '' : 'mystic'; planDirty = true; renderQueue(); queueEstimate(); };

    async function syncSecretParam(val) {
      const n = Math.max(0, Math.min(999999, parseInt(val || '0', 10) || 0));
      $('secretInput').value = n; updateSecretPreview();
      try { await api('/api/params', { secret_refreshes: String(n) }); } catch (_) {}
    }
    $('secretInput').oninput = () => updateSecretPreview();
    $('secretInput').onchange = e => syncSecretParam(e.target.value);
    $('secretMinus').onclick = () => syncSecretParam((parseInt($('secretInput').value, 10) || 0) - 1);
    $('secretPlus').onclick = () => syncSecretParam((parseInt($('secretInput').value, 10) || 0) + 1);
    document.querySelectorAll('.preset-chip').forEach(b => b.onclick = () => syncSecretParam(b.dataset.secret));

    async function syncMoreParam(val) {
      const cur = S.tasks[S.task];
      if (!cur || !cur.param) return;
      const n = Math.max(cur.param.min, Math.min(cur.param.max, parseInt(val || cur.param.min, 10) || cur.param.min));
      $('moreParamInput').value = n;
      try { await api('/api/params', { [cur.param.key]: String(n) }); } catch (_) {}
    }
    $('moreParamInput').onchange = e => syncMoreParam(e.target.value);
    $('moreParamMinus').onclick = () => syncMoreParam((parseInt($('moreParamInput').value, 10) || 1) - 1);
    $('moreParamPlus').onclick = () => syncMoreParam((parseInt($('moreParamInput').value, 10) || 0) + 1);

    async function handleStart() {
      if (S && S.alive && S.mode === 'attention' && S.attention_code === 'secret_refresh_budget') {
        $('budgetConfirmText').textContent = S.status;
        $('budgetModal').classList.add('open');
        return;
      }
      try {
        const body = {};
        if (['daily', 'farm'].includes(S.task) && planDraft) body.plan = planDraft;
        await api('/api/start', body);
        planDirty = false;
        activePage = 'monitor';
        renderAll();
      } catch (err) {
        toast(err.message, true);
      }
    }
    ['startBtn1','startBtn2','startBtn3','attContinueBtn'].forEach(id => $(id).onclick = handleStart);
    ['pauseBtn1','pauseBtn2','pauseBtn3','pauseBtn4'].forEach(id => $(id).onclick = () => api('/api/pause', {}).catch(e => toast(e.message, true)));
    ['stopBtn1','stopBtn2','stopBtn3','stopBtn4'].forEach(id => $(id).onclick = () => api('/api/stop', {}).catch(e => toast(e.message, true)));

    $('cancelBudgetBtn').onclick = () => $('budgetModal').classList.remove('open');
    $('confirmBudgetBtn').onclick = async () => {
      $('budgetModal').classList.remove('open');
      try { await api('/api/start', { confirm_secret_budget: true }); } catch (err) { toast(err.message, true); }
    };

    $('importProfileBtn').onclick = async () => {
      try {
        const r = await api('/api/import-profile', {});
        if (!r.cancelled && r.message) toast(r.message);
      } catch (err) { toast(err.message, true); }
    };

    document.querySelectorAll('.f-pill').forEach(b => b.onclick = () => {
      logFilter = b.dataset.filter;
      document.querySelectorAll('.f-pill').forEach(x => x.classList.toggle('on', x === b));
      renderMonitor();
    });

    async function openHistory() {
      try {
        const r = await api('/api/history');
        $('historyNote').textContent = r.note;
        $('historyBody').innerHTML = r.rows.length
          ? r.rows.map(row => `<tr><td class="mono">${row.date}</td><td>${row.label}</td><td>${row.outcome}</td><td class="mono">${row.active}</td><td class="mono">${row.wall}</td></tr>`).join('')
          : '<tr><td colspan="5" style="text-align:center;padding:24px;color:var(--dim)">暂无记录</td></tr>';
        $('historyModal').classList.add('open');
      } catch (err) { toast(err.message, true); }
    }
    ['openHistoryBtn1','openHistoryBtn2','openHistoryBtn3','openHistoryBtn4'].forEach(id => $(id).onclick = openHistory);
    $('closeHistoryBtn').onclick = () => $('historyModal').classList.remove('open');
    $('historyModal').onclick = e => { if (e.target === $('historyModal')) $('historyModal').classList.remove('open'); };

    // Initial load + SSE live stream
    async function boot() {
      try {
        S = await api('/api/state');
        planDraft = deepCopy(S.daily_plan);
        renderAll();
      } catch (err) {
        toast('初始化界面失败：' + err.message, true);
      }
      const es = new EventSource(`/api/events?token=${encodeURIComponent(TOKEN)}`);
      es.onmessage = ev => {
        try { S = JSON.parse(ev.data); renderAll(); } catch (_) {}
      };
    }

    window.addEventListener('pagehide', () => {
      navigator.sendBeacon(`/api/window-closed?token=${encodeURIComponent(TOKEN)}`);
    });

    boot();
  </script>
</body>
</html>
"""


def render_html(token: str) -> bytes:
    """Return the complete offline HTML document with session token injected."""
    doc = (_HTML_TEMPLATE.replace('__TOKEN__', _html.escape(token, quote=True))
           .replace('__FAVICON__', _FAVICON_SVG)
           .replace('__APP_VERSION__', APP_VERSION))
    return doc.encode('utf-8')
