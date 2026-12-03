(function () {
  "use strict";

  const state = {
    ws: null,
    map: null,
    lastOutput: null,
    activeScenario: "lobby_crowd",
  };

  const wsDot = document.getElementById("ws-dot");
  const engineTag = document.getElementById("engine-tag");
  const fsmPill = document.getElementById("fsm-pill");
  const ttsToggle = document.getElementById("tts-audio-toggle");
  const heatmapToggle = document.getElementById("heatmap-toggle");
  const obstacleSlider = document.getElementById("obstacle-slider");
  const obstacleVal = document.getElementById("obstacle-val");

  const canvas = document.getElementById("nav-canvas");
  const ctx = canvas.getContext("2d", { alpha: false });
  const CANVAS_W = 920;
  const CANVAS_H = 520;

  const scenarioTag = document.getElementById("scenario-tag");
  const scenarioHint = document.getElementById("scenario-hint");
  const eventBadge = document.getElementById("event-badge");
  const armBadge = document.getElementById("arm-badge");
  const faceStage = document.getElementById("face-stage");
  const gazeCaption = document.getElementById("gaze-caption");
  const ttsBubble = document.getElementById("tts-bubble");
  const timelineList = document.getElementById("timeline-list");

  const zIntimate = document.getElementById("z-intimate");
  const zPersonal = document.getElementById("z-personal");
  const zSocial = document.getElementById("z-social");
  const zPublic = document.getElementById("z-public");

  const kvFocus = document.getElementById("kv-focus");
  const kvEscort = document.getElementById("kv-escort");
  const kvGoal = document.getElementById("kv-goal");
  const kvGeo = document.getElementById("kv-geo");
  const kvSoc = document.getElementById("kv-soc");
  const kvSafety = document.getElementById("kv-safety");
  const kvPose = document.getElementById("kv-pose");

  const mPerc = document.getElementById("m-perc");
  const mPlan = document.getElementById("m-plan");
  const mEti = document.getElementById("m-eti");
  const mE2e = document.getElementById("m-e2e");
  const mHum = document.getElementById("m-hum");

  function syncCanvasResolution() {
    if (!ctx) return;
    const dpr = Math.max(1, Math.min(window.devicePixelRatio || 1, 3));
    const cssWidth = canvas.clientWidth || CANVAS_W / 2;
    const cssHeight = Math.round((cssWidth * CANVAS_H) / CANVAS_W);
    canvas.style.width = cssWidth + "px";
    canvas.style.height = cssHeight + "px";
    canvas.width = Math.round(cssWidth * dpr);
    canvas.height = Math.round(cssHeight * dpr);
    ctx.setTransform(dpr * (cssWidth / CANVAS_W), 0, 0, dpr * (cssHeight / CANVAS_H), 0, 0);
    ctx.imageSmoothingEnabled = true;
  }

  function worldToCanvas(x, y) {
    const map = state.map;
    if (!map) return [0, 0];
    const pad = 28;
    const sx = (CANVAS_W - pad * 2) / map.width_m;
    const sy = (CANVAS_H - pad * 2) / map.height_m;
    return [pad + x * sx, pad + y * sy];
  }

  function speakText(text) {
    if (!("speechSynthesis" in window)) return;
    if (!ttsToggle.checked || !text) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "zh-CN";
    utter.rate = 1.05;
    window.speechSynthesis.speak(utter);
  }

  function drawScene() {
    if (!ctx || !state.map) return;
    syncCanvasResolution();
    const map = state.map;
    const out = state.lastOutput;

    ctx.clearRect(0, 0, CANVAS_W, CANVAS_H);
    ctx.fillStyle = "#080c14";
    ctx.fillRect(0, 0, CANVAS_W, CANVAS_H);

    // grid
    ctx.strokeStyle = "rgba(255,255,255,0.04)";
    ctx.lineWidth = 1;
    for (let gx = 0; gx <= map.width_m; gx += 1) {
      const [x1, y1] = worldToCanvas(gx, 0);
      const [x2, y2] = worldToCanvas(gx, map.height_m);
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    }
    for (let gy = 0; gy <= map.height_m; gy += 1) {
      const [x1, y1] = worldToCanvas(0, gy);
      const [x2, y2] = worldToCanvas(map.width_m, gy);
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    }

    // heatmap
    if (heatmapToggle.checked && out && out.costmap_meta && out.costmap_meta.heatmap) {
      const heat = out.costmap_meta.heatmap;
      const rows = heat.length;
      const cols = heat[0] ? heat[0].length : 0;
      const cellW = map.width_m / cols;
      const cellH = map.height_m / rows;
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const v = heat[r][c];
          if (v < 0.08) continue;
          const [x, y] = worldToCanvas(c * cellW, r * cellH);
          const [x2, y2] = worldToCanvas((c + 1) * cellW, (r + 1) * cellH);
          const alpha = Math.min(0.45, v * 0.5);
          ctx.fillStyle = v > 0.92
            ? `rgba(30, 41, 59, ${0.55})`
            : `rgba(45, 212, 191, ${alpha})`;
          ctx.fillRect(x, y, Math.max(1, x2 - x), Math.max(1, y2 - y));
        }
      }
    }

    // obstacles
    (map.obstacles || []).forEach((obs) => {
      const [x, y] = worldToCanvas(obs.x, obs.y);
      const [x2, y2] = worldToCanvas(obs.x + obs.w, obs.y + obs.h);
      ctx.fillStyle = "rgba(148, 163, 184, 0.28)";
      ctx.strokeStyle = "rgba(148, 163, 184, 0.45)";
      ctx.lineWidth = 1;
      ctx.fillRect(x, y, x2 - x, y2 - y);
      ctx.strokeRect(x, y, x2 - x, y2 - y);
    });

    // doorways
    (map.doorways || []).forEach((door) => {
      const [x, y] = worldToCanvas(door.x, door.y);
      const [x2, y2] = worldToCanvas(door.x + door.w, door.y + door.h);
      ctx.fillStyle = "rgba(251, 191, 36, 0.25)";
      ctx.fillRect(x, y, x2 - x, y2 - y);
      ctx.fillStyle = "#fbbf24";
      ctx.font = "11px sans-serif";
      ctx.fillText(door.label || door.id, x - 8, y - 4);
    });

    // waypoints
    Object.entries(map.waypoints || {}).forEach(([id, wp]) => {
      const [x, y] = worldToCanvas(wp.x, wp.y);
      ctx.beginPath();
      ctx.arc(x, y, 4, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(56, 189, 248, 0.85)";
      ctx.fill();
      ctx.fillStyle = "rgba(148, 163, 184, 0.9)";
      ctx.font = "11px sans-serif";
      ctx.fillText(wp.label || id, x + 6, y - 6);
    });

    function drawPath(path, color, width, dash) {
      if (!path || path.length < 2) return;
      ctx.beginPath();
      path.forEach((pt, i) => {
        const [x, y] = worldToCanvas(pt[0], pt[1]);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.setLineDash(dash || []);
      ctx.lineJoin = "round";
      ctx.stroke();
      ctx.setLineDash([]);
    }

    if (out) {
      drawPath(out.geometric_path_xy, "rgba(100, 116, 139, 0.85)", 2, [5, 4]);
      drawPath(out.social_path_xy, "rgba(45, 212, 191, 0.95)", 3, null);
      drawPath(out.path_xy, "rgba(56, 189, 248, 0.55)", 1.5, [2, 3]);

      // predicted trajectories
      (out.predicted_humans || []).forEach((pred) => {
        drawPath(pred.trajectory, "rgba(251, 191, 36, 0.45)", 1.5, [3, 3]);
      });

      const focus = (out.proxemic_summary || {}).focus;
      const liveHumans = (out.observation && out.observation.humans) || [];
      const renderHumans = liveHumans.length
        ? liveHumans
        : (out.predicted_humans || []).map((p) => ({
            id: p.id,
            x: p.trajectory[0] ? p.trajectory[0][0] : 0,
            y: p.trajectory[0] ? p.trajectory[0][1] : 0,
          }));

      const thresholds = (out.proxemic_summary || {}).thresholds || {
        intimate_m: 0.45, personal_m: 1.2, social_m: 3.6, public_m: 7.5,
      };

      renderHumans.forEach((h) => {
        const [x, y] = worldToCanvas(h.x, h.y);
        if (focus && focus.id === h.id) {
          const rings = [
            [thresholds.intimate_m, "rgba(248,113,113,0.2)"],
            [thresholds.personal_m, "rgba(251,191,36,0.16)"],
            [thresholds.social_m, "rgba(56,189,248,0.1)"],
          ];
          rings.forEach(([rm, color]) => {
            const [rx] = worldToCanvas(h.x + rm, h.y);
            const radius = Math.abs(rx - x);
            ctx.beginPath();
            ctx.arc(x, y, radius, 0, Math.PI * 2);
            ctx.strokeStyle = color.replace(/0\.\d+/, "0.55");
            ctx.fillStyle = color;
            ctx.lineWidth = 1;
            ctx.fill();
            ctx.stroke();
          });
        }
        ctx.beginPath();
        ctx.arc(x, y, 7, 0, Math.PI * 2);
        ctx.fillStyle = (h.role === "companion" || h.role === "visitor") ? "#fbbf24" : "#fb923c";
        ctx.fill();
        ctx.fillStyle = "#e2e8f0";
        ctx.font = "11px sans-serif";
        ctx.fillText(h.id, x + 8, y - 6);
      });

      // robot
      const rs = out.robot_state || {};
      if (typeof rs.x === "number") {
        const [bx, by] = worldToCanvas(rs.x, rs.y);
        ctx.beginPath();
        ctx.arc(bx, by, 9, 0, Math.PI * 2);
        ctx.fillStyle = "#38bdf8";
        ctx.shadowColor = "rgba(56,189,248,0.45)";
        ctx.shadowBlur = 12;
        ctx.fill();
        ctx.shadowBlur = 0;
        const yaw = ((rs.yaw_deg || 0) * Math.PI) / 180;
        ctx.beginPath();
        ctx.moveTo(bx, by);
        ctx.lineTo(bx + Math.cos(yaw) * 16, by + Math.sin(yaw) * 16);
        ctx.strokeStyle = "#e0f2fe";
        ctx.lineWidth = 2;
        ctx.stroke();
      }
    }

    // title strip
    ctx.fillStyle = "rgba(15, 23, 42, 0.75)";
    ctx.fillRect(16, 14, 260, 28);
    ctx.fillStyle = "#99f6e4";
    ctx.font = "12px sans-serif";
    ctx.fillText("礼行智导 · 社交导航仿真", 28, 33);
  }

  function updateUI(out) {
    state.lastOutput = out;

    const fsm = out.fsm_state || "IDLE";
    fsmPill.textContent = fsm;
    fsmPill.classList.toggle("is-danger", fsm === "SAFETY_HOLD");
    fsmPill.classList.toggle("is-warn", fsm === "YIELDING" || fsm === "PASSING");

    eventBadge.textContent = out.etiquette_event || "--";
    armBadge.textContent = out.expression || "smile";
    faceStage.dataset.expr = out.expression || "smile";
    gazeCaption.textContent = fsm;
    ttsBubble.textContent = out.tts_text || "—";

    const zones = (out.proxemic_summary || {}).zones || {};
    zIntimate.textContent = zones.intimate || 0;
    zPersonal.textContent = zones.personal || 0;
    zSocial.textContent = zones.social || 0;
    zPublic.textContent = zones.public || 0;

    const focus = (out.proxemic_summary || {}).focus;
    kvFocus.textContent = focus
      ? `${focus.id} · ${focus.proxemic_zone} · ${focus.dist_m}m`
      : "--";
    kvEscort.textContent = out.escort_mode || "none";
    const goal = (out.observation || {}).goal_xy;
    kvGoal.textContent = goal ? `(${goal[0]}, ${goal[1]})` : "--";
    kvGeo.textContent = out.observation.geometric_cost != null ? String(out.observation.geometric_cost) : "--";
    kvSoc.textContent = out.observation.social_cost != null ? String(out.observation.social_cost) : "--";
    kvSafety.textContent = out.safety_ok ? "正常" : `拦截 · ${out.safety_reason || ""}`;
    kvSafety.style.color = out.safety_ok ? "" : "#f87171";
    kvPose.textContent = (out.robot_state && out.robot_state.pose_label) || "--";

    timelineList.innerHTML = "";
    (out.timeline || []).forEach((step) => {
      const el = document.createElement("span");
      el.className = "step-badge";
      el.textContent = step;
      timelineList.appendChild(el);
    });

    const m = out.metrics || {};
    mPerc.textContent = m.perception_ms != null ? m.perception_ms + " ms" : "--";
    mPlan.textContent = m.planning_ms != null ? m.planning_ms + " ms" : "--";
    mEti.textContent = m.etiquette_ms != null ? m.etiquette_ms + " ms" : "--";
    mE2e.textContent = m.e2e_ms != null ? m.e2e_ms + " ms" : "--";
    mHum.textContent = m.human_count != null ? String(m.human_count) : "--";

    scenarioHint.textContent = out.observation.scenario_hint || scenarioHint.textContent;
    speakText(out.tts_text);
    drawScene();
  }

  function connectWs() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}/ws`);
    state.ws = ws;
    ws.onopen = () => {
      wsDot.classList.add("connected");
      engineTag.textContent = "Social-Nav";
    };
    ws.onclose = () => {
      wsDot.classList.remove("connected");
      setTimeout(connectWs, 1500);
    };
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.type === "nav_output") updateUI(msg.data);
      if (msg.type === "reset_ack") {
        state.lastOutput = null;
        fsmPill.textContent = msg.data.fsm_state || "IDLE";
        fsmPill.classList.remove("is-warn", "is-danger");
        ttsBubble.textContent = "会话已重置。";
        drawScene();
      }
      if (msg.type === "connected" && msg.robot_state) {
        drawScene();
      }
    };
  }

  function runScenario(key) {
    state.activeScenario = key;
    scenarioTag.textContent = key;
    document.querySelectorAll(".nav-item[data-scenario]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.scenario === key);
    });
    const obstacle = parseFloat(obstacleSlider.value);
    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(JSON.stringify({
        type: "scenario",
        scenario_key: key,
        front_obstacle_dist_m: obstacle,
      }));
    } else {
      fetch(`/api/scenario/${key}?front_obstacle_dist_m=${obstacle}`, { method: "POST" })
        .then((r) => r.json())
        .then(updateUI);
    }
  }

  // Ensure observation includes humans for drawing — patch via API response enrichment on client:
  // We will also update server to include humans list.

  obstacleSlider.addEventListener("input", () => {
    obstacleVal.textContent = Number(obstacleSlider.value).toFixed(2) + " m";
  });
  heatmapToggle.addEventListener("change", drawScene);

  document.querySelectorAll(".nav-item[data-scenario]").forEach((btn) => {
    btn.addEventListener("click", () => runScenario(btn.dataset.scenario));
  });

  document.getElementById("btn-reset").addEventListener("click", () => {
    if (state.ws && state.ws.readyState === WebSocket.OPEN) {
      state.ws.send(JSON.stringify({ type: "reset" }));
    } else {
      fetch("/api/reset", { method: "POST" });
    }
    window.speechSynthesis && window.speechSynthesis.cancel();
  });

  window.addEventListener("resize", () => drawScene());

  fetch("/api/map")
    .then((r) => r.json())
    .then((map) => {
      state.map = map;
      drawScene();
      connectWs();
      // auto-run first scenario for immediate demo
      setTimeout(() => runScenario("lobby_crowd"), 400);
    })
    .catch((err) => {
      console.error(err);
      ttsBubble.textContent = "地图加载失败，请检查服务是否启动。";
    });
})();
