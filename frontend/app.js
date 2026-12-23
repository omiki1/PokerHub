// 网页只负责显示和提交动作。
// 能不能出牌、这一回合谁得分、整局谁赢，都等服务器的 WebSocket 消息。
// 抽牌比点和斗地主共用这一份代码：牌局状态分别放在 game 和 ddz 里。
const SUIT = { S: "♠", H: "♥", D: "♦", C: "♣" };

// 斗地主的点数：3 最小，2 比 A 大，大小王最大。
const DDZ_POINT = { J: 11, Q: 12, K: 13, A: 14, "2": 15, BJ: 16, RJ: 17 };

// 快捷互动白名单：编号必须和后端 main.py 里的 QUICK_MESSAGES 保持一致。
const QUICK_PHRASES = [
  { id: "well_played", text: "打得好" },
  { id: "your_turn", text: "等你出牌" },
  { id: "again", text: "再来一局" },
  { id: "beautiful", text: "漂亮" },
  { id: "take_your_time", text: "慢慢想" },
  { id: "good_luck", text: "祝你好运" },
];
const QUICK_REACTIONS = [
  { id: "thumbs_up", text: "👍", label: "赞" },
  { id: "clap", text: "👏", label: "鼓掌" },
  { id: "laugh", text: "😄", label: "开心" },
  { id: "think", text: "🤔", label: "思考" },
  { id: "fire", text: "🔥", label: "火热" },
  { id: "cheer", text: "💪", label: "加油" },
  { id: "party", text: "🎉", label: "庆祝" },
  { id: "sweat", text: "😅", label: "汗" },
];

const { createApp } = Vue;

createApp({
  data() {
    return {
      panel: "lobby",
      authMode: "login",
      authReady: false,
      authBusy: false,
      authError: "",
      authNotice: "",
      authFieldErrors: { username: "", password: "", confirm: "" },
      token: "",
      user: null,
      form: { username: "", password: "", confirm: "", nickname: "" },
      showPassword: false,
      showConfirm: false,
      soundPanelOpen: false,
      audioSettings: window.PokerAudio
        ? window.PokerAudio.getSettings()
        : { bgm: true, sfx: true, bgmVolume: 0.35, sfxVolume: 0.7 },
      message: "",
      messageBad: false,
      rules: { title: "", lines: [] },
      rulesGame: "poker",
      rulesOpen: false,
      rulesLoading: false,
      history: [],
      game: null,
      starting: "",
      waiting: false,
      waitGame: "poker",
      waitingText: "",
      friendModalOpen: false,
      friendRoom: null,
      friendBusy: false,
      friendAction: "",
      friendRoomError: "",
      roomCodeInput: "",
      quickPanelOpen: false,
      quickPhrases: QUICK_PHRASES,
      quickReactions: QUICK_REACTIONS,
      quickFeed: { poker: [], ddz: [] },
      quickTimers: {},
      ws: null,
      connecting: null,
      // 斗地主
      ddz: null,
      ddzSelection: [],
      ddzHintOptions: [],
      ddzHintIndex: 0,
      rematchWaiting: false,
      ddzBoom: false,
      ddzBoomKind: "炸弹",
      ddzBoomTimer: null,
      viewportWidth: window.innerWidth,
    };
  },

  computed: {
    avatarLetter() {
      const name = (this.user && (this.user.nickname || this.user.username)) || "旅";
      return Array.from(name)[0];
    },
    soundButtonLabel() {
      const bgm = this.audioSettings.bgm ? "音乐开" : "音乐关";
      const sfx = this.audioSettings.sfx ? "音效开" : "音效关";
      return `声音设置（${bgm}，${sfx}）`;
    },
    sortedHand() {
      if (!this.game) return [];
      return this.game.you.hand.slice().sort((a, b) => this.point(b) - this.point(a));
    },
    canDraw() {
      const game = this.game;
      if (!game || game.status !== "playing" || !game.you.is_turn) return false;
      return !game.you.drew_this_turn && game.you.deck_left > 0 && game.you.hand.length < game.limits.hand;
    },
    board() {
      const game = this.game;
      if (!game) return { you: null, opponent: null, caption: "" };
      if (game.table.you || game.table.opponent) {
        return { you: game.table.you, opponent: game.table.opponent, caption: "本回合" };
      }
      if (game.last_trick) {
        const words = { you: "你赢得这一回合", opponent: "你输掉这一回合", draw: "这一回合平局" };
        return {
          you: game.last_trick.you,
          opponent: game.last_trick.opponent,
          caption: words[game.last_trick.result],
        };
      }
      return { you: null, opponent: null, caption: "等待出牌" };
    },
    ddzHand() {
      if (!this.ddz) return [];
      // 大牌放右边，和牌桌上的习惯一致。
      return this.ddz.you.hand.slice().sort((a, b) => this.ddzPoint(b) - this.ddzPoint(a));
    },
    ddzSelfRole() {
      const game = this.ddz;
      if (!game) return "";
      // 叫分还没定下地主时，谁都不是农民。底牌盖着就说明地主未定。
      if (game.bottom_hidden) return "待定";
      return game.you.is_landlord ? "地主" : "农民";
    },
    ddzRivalViews() {
      const game = this.ddz;
      if (!game) return [];
      const settled = !game.bottom_hidden;
      const rows = game.others.map((rival) => {
        let role = "待定";
        let relation = "pending";
        if (settled) {
          if (rival.is_landlord) {
            role = "地主";
            relation = "landlord";
          } else {
            role = "农民";
            relation = game.you.is_landlord ? "rival" : "ally";
          }
        }
        const name = this.loreName(rival.name);
        return { ...rival, role, relation, avatar: Array.from(name)[0] || "客" };
      });
      // 上家摆左边、下家摆右边，和出牌方向一致。
      return rows.sort((a, b) => (a.side === "left" ? 0 : 1) - (b.side === "left" ? 0 : 1));
    },
    ddzPreview() {
      const game = this.ddz;
      if (!game || game.phase !== "playing" || !this.ddzSelection.length) return null;
      const rules = window.DDZRules;
      if (!rules) return null;
      const count = this.ddzSelection.length;
      const combo = rules.parseCombo(this.ddzSelection);
      if (!combo) {
        return { ok: false, label: "不成牌型", detail: "这几张牌凑不出合法牌型", count };
      }
      const top = game.top;
      if (!top) return { ok: true, label: combo.label, detail: "你先手，可以出", count };
      let target = { kind: top.kind, main: top.main, size: top.size, label: top.label };
      if (!target.kind) target = rules.parseCombo(top.cards);
      if (!target) return { ok: true, label: combo.label, detail: "选牌可出，以服务器判定为准", count };
      if (!rules.comboBeats(combo, target)) {
        return { ok: false, label: combo.label, detail: `压不过上家的${target.label}`, count };
      }
      return { ok: true, label: combo.label, detail: `可以压过${target.label}`, count };
    },
    ddzResultReason() {
      const reason = this.ddz && this.ddz.result ? this.ddz.result.reason : "";
      return this.loreLine(reason).replace(/（春天，倍数翻倍）$/, "");
    },
    ddzHandStyle() {
      // 手机上手牌排成一排。按可用宽度和手牌张数算重叠量：
      // 17 张农民牌和 20 张地主牌都尽量一眼看全，同时露出每张牌左侧的点数。
      const count = this.ddzHand.length;
      if (!count || this.viewportWidth > 640) return {};
      const appWidth = Math.min(this.viewportWidth - 20, 1180);
      const available = Math.max(200, appWidth - 56);
      const cardWidth = this.viewportWidth <= 360 ? 46 : 50;
      const maxStep = 29;
      const step = Math.min(maxStep, (available - cardWidth) / Math.max(1, count - 1));
      const overlap = Math.round((step - cardWidth) * 10) / 10;
      return {
        "--ddz-mobile-overlap": overlap + "px",
        "--ddz-mobile-card-width": cardWidth + "px",
      };
    },
    ddzCaption() {
      const game = this.ddz;
      if (!game) return "";
      if (game.phase === "finished") return "本局结束 · 尘埃落定";
      const rival = game.others.find((item) => item.is_turn || item.is_bid_turn);
      const mine = game.you.is_turn || game.you.is_bid_turn;
      const who = this.loreName(rival ? rival.name : "");
      if (game.phase === "bidding") {
        if (mine) return game.bid_high ? `轮到你叫分 · 当前最高 ${game.bid_high} 分` : "轮到你叫分";
        return `${who || "其他玩家"} 正在叫分…`;
      }
      if (mine) return game.top ? "轮到你出牌 · 压过桌面上的牌" : "轮到你出牌 · 你先手";
      return game.bot_thinking ? `${who} 正在思考…` : `等待 ${who} 出牌…`;
    },
    waitText() {
      if (this.waitGame === "ddz") return "三位旅人凑齐后会自动开局。";
      return "另一位旅人入席后会自动开局。";
    },
    resumeTarget() {
      if (this.waiting) return this.waitGame === "ddz" ? "ddz" : "poker";
      if (this.friendRoom) return this.friendRoom.game === "ddz" ? "ddz" : "poker";
      if (this.ddz && this.ddz.phase !== "finished") return "ddz";
      if (this.game && this.game.status === "playing") return "poker";
      return "";
    },
    visibleQuickFeed() {
      const game = this.panel === "ddz" ? "ddz" : "poker";
      return this.quickFeed[game] || [];
    },
    roomSeatList() {
      if (!this.friendRoom) return [];
      const seats = (this.friendRoom.members || []).slice(0, this.friendRoom.capacity);
      while (seats.length < this.friendRoom.capacity) seats.push(null);
      return seats;
    },
  },

  async mounted() {
    window.addEventListener("keydown", this.onDdzKeydown);
    window.addEventListener("resize", this.onViewportResize);
    window.addEventListener("pointerdown", this.onSoundOutsidePointer);
    this.token = localStorage.getItem("pokerhub_token") || "";
    if (this.token) {
      try {
        this.user = await this.api("/api/me");
        this.form.nickname = this.user.nickname;
        this.panel = "lobby";
        this.connect().catch(() => {});
      } catch (error) {
        this.clearSession();
        this.authMode = "login";
        this.authError = error.status === 401
          ? error.message || "登录已失效，请重新登录"
          : "暂时连不上服务器，请确认服务已启动后重试";
      }
    }
    this.authReady = true;
  },

  beforeUnmount() {
    window.removeEventListener("keydown", this.onDdzKeydown);
    window.removeEventListener("resize", this.onViewportResize);
    window.removeEventListener("pointerdown", this.onSoundOutsidePointer);
    if (this.ddzBoomTimer) clearTimeout(this.ddzBoomTimer);
    this.clearQuickFeed();
    this.disconnectSocket();
  },

  methods: {
    onViewportResize() {
      this.viewportWidth = window.innerWidth;
    },

    note(text, isError) {
      this.message = text;
      this.messageBad = Boolean(isError);
    },

    toggleSoundPanel() {
      this.soundPanelOpen = !this.soundPanelOpen;
      if (this.soundPanelOpen && window.PokerAudio) window.PokerAudio.unlock();
    },

    onSoundOutsidePointer(event) {
      if (!this.soundPanelOpen) return;
      const dock = document.querySelector(".sound-dock");
      if (dock && !dock.contains(event.target)) this.soundPanelOpen = false;
    },

    syncAudioSettings() {
      if (window.PokerAudio) this.audioSettings = window.PokerAudio.getSettings();
    },

    toggleBgm() {
      if (!window.PokerAudio) return;
      window.PokerAudio.setBgmEnabled(!this.audioSettings.bgm);
      this.syncAudioSettings();
    },

    toggleSfx() {
      if (!window.PokerAudio) return;
      const next = !this.audioSettings.sfx;
      window.PokerAudio.setSfxEnabled(next);
      this.syncAudioSettings();
      if (next) this.playSfx("select");
    },

    setBgmVolume(event) {
      if (!window.PokerAudio) return;
      window.PokerAudio.setBgmVolume(Number(event.target.value) / 100);
      this.syncAudioSettings();
    },

    setSfxVolume(event) {
      if (!window.PokerAudio) return;
      window.PokerAudio.setSfxVolume(Number(event.target.value) / 100);
      this.syncAudioSettings();
    },

    playSfx(name) {
      if (window.PokerAudio) window.PokerAudio.play(name);
    },

    openFriendModal() {
      if (!this.requireLogin() || this.starting) return;
      this.friendModalOpen = true;
      this.friendRoomError = "";
      this.friendBusy = false;
      this.friendAction = "";
      this.roomCodeInput = "";
      this.soundPanelOpen = false;
      this.quickPanelOpen = false;
      this.playSfx("click");
    },

    closeFriendModal() {
      if (this.friendBusy) return;
      this.friendModalOpen = false;
      this.friendRoomError = "";
    },

    async createFriendRoom() {
      if (this.friendBusy || !this.requireLogin()) return;
      const game = this.panel === "ddz" ? "ddz" : "poker";
      this.friendBusy = true;
      this.friendAction = "create";
      this.friendRoomError = "";
      try {
        await this.send({ type: "room_create", game });
      } catch (error) {
        this.friendBusy = false;
        this.friendAction = "";
        this.friendRoomError = error.message || "创建好友房失败";
      }
    },

    async joinFriendRoom() {
      if (this.friendBusy || !this.requireLogin()) return;
      const code = this.roomCodeInput.trim().toUpperCase();
      if (!/^[A-Z0-9]{6}$/.test(code)) {
        this.friendRoomError = "请输入 6 位房间号（字母和数字）";
        this.playSfx("pass");
        return;
      }
      this.roomCodeInput = code;
      this.friendBusy = true;
      this.friendAction = "join";
      this.friendRoomError = "";
      try {
        await this.send({ type: "room_join", code });
      } catch (error) {
        this.friendBusy = false;
        this.friendAction = "";
        this.friendRoomError = error.message || "加入好友房失败";
      }
    },

    async leaveFriendRoom() {
      if (!this.friendRoom) return;
      try {
        await this.send({ type: "room_leave" });
        this.playSfx("click");
      } catch (error) {
        this.note(error.message, true);
      }
    },

    async copyRoomCode() {
      if (!this.friendRoom) return;
      const code = this.friendRoom.code;
      try {
        if (!navigator.clipboard || !navigator.clipboard.writeText) throw new Error("clipboard unavailable");
        await navigator.clipboard.writeText(code);
        this.note("房间号 " + code + " 已复制，发给朋友吧");
        this.playSfx("click");
      } catch (_error) {
        this.note("复制失败，请手动记下房间号：" + code, true);
      }
    },

    openQuickPanel() {
      const current = this.panel === "ddz" ? this.ddz : this.game;
      if (!this.user || !current || current.mode !== "match") return;
      this.quickPanelOpen = true;
      this.soundPanelOpen = false;
      this.friendModalOpen = false;
      this.playSfx("click");
    },

    closeQuickPanel() {
      this.quickPanelOpen = false;
    },

    async sendQuickMessage(id) {
      if (!this.user) return;
      const game = this.panel === "ddz" ? "ddz" : "poker";
      this.quickPanelOpen = false;
      try {
        await this.send({ type: "quick_message", game, id });
      } catch (error) {
        this.note(error.message, true);
      }
    },

    receiveQuickMessage(payload) {
      if (!payload || (payload.game !== "poker" && payload.game !== "ddz")) return;
      if (payload.kind !== "phrase" && payload.kind !== "emoji") return;
      const text = String(payload.text || "");
      if (!text) return;
      const game = payload.game;
      const list = this.quickFeed[game];
      const item = {
        key: Date.now() + "-" + Math.random().toString(36).slice(2, 7),
        game,
        from: payload.from,
        name: String(payload.name || "旅人"),
        kind: payload.kind,
        text,
        own: Boolean(this.user && payload.from === this.user.id),
      };
      list.push(item);
      if (list.length > 4) list.shift();
      this.playSfx(payload.kind === "emoji" ? "select" : "point");
      this.quickTimers[item.key] = setTimeout(() => {
        const index = this.quickFeed[game].findIndex((entry) => entry.key === item.key);
        if (index >= 0) this.quickFeed[game].splice(index, 1);
        delete this.quickTimers[item.key];
      }, 6150);
    },

    clearQuickFeed(game) {
      const names = game ? [game] : ["poker", "ddz"];
      for (const name of names) {
        for (const item of this.quickFeed[name] || []) {
          const timer = this.quickTimers[item.key];
          if (timer !== undefined) clearTimeout(timer);
          delete this.quickTimers[item.key];
        }
        this.quickFeed[name] = [];
      }
      this.quickPanelOpen = false;
    },

    requireLogin() {
      if (this.user && this.token) return true;
      this.authReady = true;
      this.authMode = "login";
      this.authNotice = "";
      this.authError = "请先登录后再继续";
      return false;
    },

    async api(path, options) {
      const headers = { "Content-Type": "application/json" };
      if (this.token) headers.Authorization = "Bearer " + this.token;
      let response;
      try {
        response = await fetch(path, Object.assign({ headers }, options || {}));
      } catch (_error) {
        const error = new Error("无法连接服务器，请确认服务已启动后重试");
        error.network = true;
        throw error;
      }
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        const detail = data.detail;
        const error = new Error(
          typeof detail === "string" ? detail : response.status === 401 ? "请先登录" : "请求失败"
        );
        error.status = response.status;
        if (response.status === 401 && this.token && path !== "/api/login" && path !== "/api/register") {
          this.expireSession(error.message);
        }
        throw error;
      }
      return data;
    },

    setAuthMode(mode) {
      if (this.authBusy || (mode !== "login" && mode !== "register") || this.authMode === mode) return;
      this.playSfx("click");
      this.authMode = mode;
      this.authError = "";
      this.authNotice = "";
      this.authFieldErrors = { username: "", password: "", confirm: "" };
      this.form.password = "";
      this.form.confirm = "";
      this.showPassword = false;
      this.showConfirm = false;
      this.$nextTick(() => {
        if (this.$refs.usernameInput && !this.form.username) this.$refs.usernameInput.focus();
      });
    },

    onAuthTabKeydown(event) {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      event.preventDefault();
      const next = this.authMode === "login" ? "register" : "login";
      this.setAuthMode(next);
      this.$nextTick(() => {
        const tab = this.$refs[next === "login" ? "loginTab" : "registerTab"];
        if (tab) tab.focus();
      });
    },

    clearAuthField(field) {
      if (field in this.authFieldErrors) this.authFieldErrors[field] = "";
      this.authError = "";
      this.authNotice = "";
    },

    validateAuth() {
      const errors = { username: "", password: "", confirm: "" };
      if (!this.form.username) errors.username = "请输入用户名";
      else if (!/^[A-Za-z0-9_]{3,16}$/.test(this.form.username)) {
        errors.username = "用户名需为 3–16 位字母、数字或下划线";
      }
      if (!this.form.password) errors.password = "请输入密码";
      else if (this.form.password.length < 4 || this.form.password.length > 32) {
        errors.password = "密码长度需为 4–32 个字符";
      }
      if (this.authMode === "register") {
        if (!this.form.confirm) errors.confirm = "请再次输入密码";
        else if (this.form.confirm !== this.form.password) errors.confirm = "两次输入的密码不一致";
      }
      this.authFieldErrors = errors;
      if (errors.username || errors.password || errors.confirm) {
        const invalid = errors.username ? "auth-username" : errors.password ? "auth-password" : "auth-confirm";
        this.$nextTick(() => {
          const input = document.getElementById(invalid);
          if (input) input.focus();
        });
        return false;
      }
      return true;
    },

    async submitAuth() {
      if (this.authBusy) return;
      this.authError = "";
      this.authNotice = "";
      if (!this.validateAuth()) return;
      this.authBusy = true;
      const registering = this.authMode === "register";
      try {
        const data = await this.api(registering ? "/api/register" : "/api/login", {
          method: "POST",
          body: JSON.stringify({
            username: this.form.username,
            password: this.form.password,
          }),
        });
        this.keepLogin(data);
        this.soundPanelOpen = false;
        this.authMode = "login";
        this.form.password = "";
        this.form.confirm = "";
        this.showPassword = false;
        this.showConfirm = false;
        this.panel = "lobby";
        this.note(registering ? "注册成功，欢迎来到灰烬大厅" : "欢迎回来，" + data.user.nickname);
        this.playSfx("turn");
        this.connect().catch((error) => this.note(error.message, true));
      } catch (error) {
        this.authError = error.message || "操作失败，请稍后重试";
      } finally {
        this.authBusy = false;
      }
    },

    keepLogin(data) {
      this.token = data.token;
      this.user = data.user;
      this.form.nickname = data.user.nickname;
      this.authError = "";
      this.authNotice = "";
      this.authFieldErrors = { username: "", password: "", confirm: "" };
      localStorage.setItem("pokerhub_token", data.token);
    },

    disconnectSocket() {
      const socket = this.ws;
      this.ws = null;
      this.connecting = null;
      if (!socket) return;
      socket.onopen = null;
      socket.onmessage = null;
      socket.onerror = null;
      socket.onclose = null;
      try {
        socket.close();
      } catch (_error) {
        // 连接可能还在建立中，丢掉引用即可。
      }
    },

    resetGameState() {
      this.game = null;
      this.ddz = null;
      this.ddzSelection = [];
      this.ddzHintOptions = [];
      this.ddzHintIndex = 0;
      this.rematchWaiting = false;
      this.waiting = false;
      this.waitGame = "poker";
      this.waitingText = "";
      this.starting = "";
      this.history = [];
      this.rules = { title: "", lines: [] };
      this.rulesGame = "poker";
      this.rulesOpen = false;
      this.rulesLoading = false;
      this.friendRoom = null;
      this.friendModalOpen = false;
      this.friendBusy = false;
      this.friendAction = "";
      this.friendRoomError = "";
      this.roomCodeInput = "";
      this.clearQuickFeed();
      this.clearDdzBoom();
    },

    clearSession() {
      // 多个标签页共用 localStorage：只清理属于当前标签页的令牌，
      // 别让旧标签页收到下线通知时把新标签页刚写入的令牌删掉。
      if (this.token && localStorage.getItem("pokerhub_token") === this.token) {
        localStorage.removeItem("pokerhub_token");
      }
      this.token = "";
      this.user = null;
      this.disconnectSocket();
      this.resetGameState();
      this.message = "";
      this.messageBad = false;
      this.panel = "lobby";
    },

    expireSession(reason) {
      if (!this.user && !this.token) {
        if (reason) this.authError = reason;
        return;
      }
      this.clearSession();
      this.authReady = true;
      this.authMode = "login";
      this.authNotice = "";
      this.authError = reason || "登录已失效，请重新登录";
      this.form.password = "";
      this.form.confirm = "";
      this.showPassword = false;
      this.showConfirm = false;
    },

    async logout() {
      try {
        await this.api("/api/logout", { method: "POST" });
      } catch (_error) {
        // 无论服务器是否可达，本地都清理登录态。
      }
      this.clearSession();
      this.authReady = true;
      this.authMode = "login";
      this.authError = "";
      this.authFieldErrors = { username: "", password: "", confirm: "" };
      this.form.password = "";
      this.form.confirm = "";
      this.showPassword = false;
      this.showConfirm = false;
      this.authNotice = "已安全退出，期待下次入席。";
    },

    async loadMe() {
      try {
        this.user = await this.api("/api/me");
        this.form.nickname = this.user.nickname;
      } catch (error) {
        if (this.user) this.note(error.message, true);
      }
    },

    async loadRules() {
      this.rulesLoading = true;
      try {
        const path = this.rulesGame === "ddz" ? "/api/rules/ddz" : "/api/rules";
        this.rules = await this.api(path);
      } catch (error) {
        if (this.user) this.note(error.message, true);
      } finally {
        this.rulesLoading = false;
      }
    },

    async openRules(game) {
      this.soundPanelOpen = false;
      this.quickPanelOpen = false;
      this.friendModalOpen = false;
      this.playSfx("click");
      this.rulesGame = game === "ddz" ? "ddz" : "poker";
      this.rulesOpen = true;
      this.rules = { title: "", lines: [] };
      await this.loadRules();
    },

    closeRules() {
      if (!this.rulesOpen) return;
      this.rulesOpen = false;
      this.playSfx("click");
    },

    async showRules(game) {
      this.playSfx("click");
      this.rulesGame = game;
      this.rules = { title: "", lines: [] };
      await this.loadRules();
    },

    async openPanel(name) {
      if (!this.requireLogin()) return;
      const pages = ["lobby", "poker", "ddz", "history", "profile"];
      if (!pages.includes(name)) return;
      this.soundPanelOpen = false;
      this.quickPanelOpen = false;
      this.friendModalOpen = false;
      if (this.panel !== name) this.playSfx("click");
      this.panel = name;
      this.message = "";
      this.rulesOpen = false;
      if (name === "profile") await this.loadMe();
      if (name === "history") await this.loadHistory();
    },

    async saveProfile() {
      try {
        this.user = await this.api("/api/me", {
          method: "PATCH",
          body: JSON.stringify({ nickname: this.form.nickname }),
        });
        this.note("昵称已保存");
      } catch (error) {
        this.note(error.message, true);
      }
    },

    async loadHistory() {
      try {
        this.history = await this.api("/api/me/history");
        if (this.user) await this.loadMe();
      } catch (error) {
        this.note(error.message, true);
      }
    },

    connect() {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) return Promise.resolve();
      if (this.connecting) return this.connecting;
      if (!this.token || !this.user) return Promise.reject(new Error("请先登录"));

      const protocol = location.protocol === "https:" ? "wss" : "ws";
      let socket;
      try {
        socket = new WebSocket(protocol + "://" + location.host + "/ws");
      } catch (_error) {
        return Promise.reject(new Error("实时连接失败，请稍后重试"));
      }
      this.ws = socket;

      let settle;
      let settled = false;
      const pending = new Promise((resolve, reject) => {
        settle = { resolve, reject };
      }).finally(() => {
        if (this.connecting === pending) this.connecting = null;
      });
      this.connecting = pending;

      const fail = (message) => {
        if (settled) return;
        settled = true;
        if (this.ws === socket) this.ws = null;
        try {
          socket.close();
        } catch (_error) {
          // 连接可能已经关闭，忽略即可。
        }
        settle.reject(new Error(message));
      };

      socket.onopen = () => {
        if (this.ws !== socket) return;
        settled = true;
        socket.send(JSON.stringify({ type: "hello", token: this.token }));
        settle.resolve();
      };
      socket.onmessage = (event) => {
        if (this.ws !== socket) return;
        let message;
        try {
          message = JSON.parse(event.data);
        } catch (_error) {
          return;
        }
        this.onMessage(message);
      };
      socket.onerror = () => fail("实时连接失败，请稍后重试");
      socket.onclose = (event) => {
        if (!settled) {
          fail("实时连接已断开，请稍后重试");
          return;
        }
        if (this.ws === socket) this.ws = null;
        if (event.code === 4001) {
          this.expireSession("账号已在另一处登录，请重新登录");
        } else if (event.code === 4401) {
          this.expireSession("登录已失效，请重新登录");
        }
      };
      return pending;
    },

    async send(payload) {
      await this.connect();
      if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
        throw new Error("实时连接已断开，请稍后重试");
      }
      this.ws.send(JSON.stringify(payload));
    },

    onMessage(message) {
      if (message.type === "ready") return;
      if (message.type === "room_state") {
        this.friendRoom = message;
        this.friendModalOpen = false;
        this.friendBusy = false;
        this.friendAction = "";
        this.friendRoomError = "";
        this.waiting = false;
        this.waitingText = "";
        this.starting = "";
        this.quickPanelOpen = false;
        this.message = "";
        this.messageBad = false;
        this.panel = message.game === "ddz" ? "ddz" : "poker";
        return;
      }
      if (message.type === "room_left") {
        this.friendRoom = null;
        if (!this.friendBusy) {
          this.friendModalOpen = false;
          this.friendRoomError = "";
          this.friendAction = "";
          this.note(message.message || "已离开好友房");
        }
        return;
      }
      if (message.type === "quick_message") {
        this.receiveQuickMessage(message);
        return;
      }
      if (message.type === "waiting") {
        this.waiting = true;
        this.waitGame = message.game === "ddz" ? "ddz" : "poker";
        this.waitingText = message.message || this.waitText;
        this.starting = "";
        this.friendRoom = null;
        this.friendModalOpen = false;
        this.friendBusy = false;
        this.friendAction = "";
        this.friendRoomError = "";
        this.message = "";
        this.messageBad = false;
        this.panel = this.waitGame;
        return;
      }
      if (message.type === "cancelled") {
        this.waiting = false;
        this.waitingText = "";
        this.starting = "";
        this.note(message.message || "已取消匹配");
        return;
      }
      if (message.type === "error") {
        this.starting = "";
        if (this.friendBusy) {
          this.friendBusy = false;
          this.friendAction = "";
          this.friendRoomError = message.message || "操作失败";
          this.playSfx("pass");
          return;
        }
        this.note(message.message, true);
        return;
      }
      if (message.type === "rematch_waiting") {
        this.rematchWaiting = true;
        this.note(message.message);
        return;
      }
      if (message.type === "state") {
        this.applyState(message);
        return;
      }
      if (message.type === "ddz_state") {
        this.applyDdz(message);
        return;
      }
      if (message.type === "hint") {
        this.applyHint(message.options);
      }
    },

    applyState(state) {
      const previous = this.game;
      const wasMyTurn = Boolean(previous && previous.status === "playing" && previous.you.is_turn);
      const oldScore = previous ? previous.you.score + previous.opponent.score : -1;
      const newScore = state.you.score + state.opponent.score;
      const freshDeal = state.status === "playing" && state.round_no === 1
        && (!previous || previous.status === "finished");
      const drewCard = Boolean(
        previous && previous.status === "playing" && state.status === "playing"
        && state.you.deck_left === previous.you.deck_left - 1
        && state.you.hand.length === previous.you.hand.length + 1
      );
      const finishedNow = Boolean(previous && previous.status === "playing" && state.status === "finished");
      const scored = Boolean(previous && state.last_trick && newScore > oldScore && !finishedNow);
      let reacted = false;
      if (freshDeal) { this.playSfx("deal"); reacted = true; }
      if (drewCard) { this.playSfx("draw"); reacted = true; }
      if (scored) { this.playSfx("point"); reacted = true; }
      if (finishedNow) { this.playSfx(state.winner === "you" ? "win" : "lose"); reacted = true; }
      if (!reacted && previous && state.status === "playing" && state.you.is_turn && !wasMyTurn) {
        this.playSfx("turn");
      }
      this.waiting = false;
      this.waitingText = "";
      this.starting = "";
      // 最后一位加入好友房的玩家只会收到开局 state，不会先收到 room_state；
      // 所以任何对局状态到来时都要收起“正在加入”的弹层。
      this.friendModalOpen = false;
      this.friendBusy = false;
      this.friendAction = "";
      this.friendRoomError = "";
      this.game = state;
      this.panel = "poker";
      if (this.friendRoom && this.friendRoom.game === "poker") {
        this.friendRoom = null;
        this.friendModalOpen = false;
        this.friendBusy = false;
        this.friendAction = "";
        this.friendRoomError = "";
      }
      if (freshDeal) this.clearQuickFeed("poker");
      this.message = "";
      this.rematchWaiting = false;
      if (state.status === "finished" && this.user) this.loadHistory();
    },

    // ----- 斗地主 -----

    applyDdz(state) {
      const previous = this.ddz;
      const before = previous ? previous.bombs : 0;
      const freshDeal = !previous || previous.phase === "finished";
      const bombEvent = state.bombs > before;
      const finishedNow = Boolean(
        previous && previous.phase !== "finished" && state.phase === "finished" && state.result
      );
      const wasMyTurn = Boolean(previous && (previous.you.is_turn || previous.you.is_bid_turn));
      const nowMyTurn = Boolean(state.you.is_turn || state.you.is_bid_turn);
      this.waiting = false;
      this.waitingText = "";
      this.starting = "";
      this.friendModalOpen = false;
      this.friendBusy = false;
      this.friendAction = "";
      this.friendRoomError = "";
      this.ddz = state;
      this.panel = "ddz";
      if (this.friendRoom && this.friendRoom.game === "ddz") {
        this.friendRoom = null;
        this.friendModalOpen = false;
        this.friendBusy = false;
        this.friendAction = "";
        this.friendRoomError = "";
      }
      if (freshDeal) this.clearQuickFeed("ddz");
      this.message = "";
      this.rematchWaiting = false;
      // 炸弹或王炸一出，倍数就翻倍。牌桌上闪一下，让这一下更有分量。
      if (bombEvent) {
        const latest = state.log[state.log.length - 1] || "";
        this.flashDdzBoom(latest.includes("王炸") ? "王炸" : "炸弹");
        this.playSfx("bomb");
      }
      if (freshDeal && state.phase !== "finished") this.playSfx("deal");
      if (finishedNow) this.playSfx(state.result.you_win ? "win" : "lose");
      if (
        previous && previous.phase !== "finished" && state.phase !== "finished"
        && nowMyTurn && !wasMyTurn && !bombEvent
      ) {
        this.playSfx("turn");
      }
      // 出掉的牌要从选中的牌里去掉；轮不到自己就清空。
      this.ddzSelection = this.ddzSelection.filter((card) => state.you.hand.includes(card));
      this.ddzHintOptions = [];
      this.ddzHintIndex = 0;
      if (state.phase !== "playing" || !state.you.is_turn) this.ddzSelection = [];
      if (state.phase === "finished" && this.user) this.loadHistory();
      this.scrollDdzLog();
    },

    flashDdzBoom(kind) {
      if (this.ddzBoomTimer) clearTimeout(this.ddzBoomTimer);
      this.ddzBoomKind = kind;
      this.ddzBoom = true;
      this.ddzBoomTimer = setTimeout(() => {
        this.ddzBoom = false;
        this.ddzBoomTimer = null;
      }, 1100);
    },

    clearDdzBoom() {
      if (this.ddzBoomTimer) {
        clearTimeout(this.ddzBoomTimer);
        this.ddzBoomTimer = null;
      }
      this.ddzBoom = false;
    },

    scrollDdzLog() {
      this.$nextTick(() => {
        const list = this.$refs.ddzLog;
        if (list) list.scrollTop = list.scrollHeight;
      });
    },

    applyHint(options) {
      this.ddzHintOptions = options || [];
      if (!this.ddzHintOptions.length) {
        this.ddzSelection = [];
        // 压不过是很正常的局面，不是出错，用普通提示就好。
        this.note("没有能压过的牌，只能点「不出」");
        return;
      }
      // 连着点「提示」就在几种打法之间轮着换。
      const option = this.ddzHintOptions[this.ddzHintIndex % this.ddzHintOptions.length];
      const order = this.ddzHintIndex + 1;
      this.ddzHintIndex = order % this.ddzHintOptions.length;
      this.ddzSelection = option.cards.slice();
      const total = this.ddzHintOptions.length;
      this.note(total > 1 ? `提示 ${((order - 1) % total) + 1}/${total}：${option.label}，再点一次换一种` : `提示：${option.label}`);
    },

    ddzPoint(card) {
      if (card === "BJ" || card === "RJ") return DDZ_POINT[card];
      return DDZ_POINT[card.slice(1)] || Number(card.slice(1));
    },
    ddzRank(card) {
      if (card === "BJ") return "小王";
      if (card === "RJ") return "大王";
      return card.slice(1);
    },
    // 手牌左上角位置很窄，大小王只写「小」「大」，下面配个「王」字。
    ddzCorner(card) {
      if (card === "BJ") return "小";
      if (card === "RJ") return "大";
      return card.slice(1);
    },
    ddzSuit(card) {
      if (card === "BJ" || card === "RJ") return "王";
      return SUIT[card[0]] || card[0];
    },
    ddzRed(card) {
      return card === "RJ" || card[0] === "H" || card[0] === "D";
    },
    ddzJoker(card) {
      return card === "BJ" || card === "RJ";
    },
    signed(value) {
      return value > 0 ? "+" + value : String(value);
    },

    async startDdzSolo() {
      if (!this.requireLogin() || this.starting) return;
      this.soundPanelOpen = false;
      this.friendModalOpen = false;
      this.quickPanelOpen = false;
      this.playSfx("click");
      this.panel = "ddz";
      this.message = "";
      this.waitingText = "";
      this.ddzSelection = [];
      this.starting = "ddz_solo";
      try {
        await this.send({ type: "ddz_solo" });
      } catch (error) {
        this.starting = "";
        this.note(error.message, true);
      }
    },

    async startDdzMatch() {
      if (!this.requireLogin() || this.starting) return;
      this.soundPanelOpen = false;
      this.friendModalOpen = false;
      this.quickPanelOpen = false;
      this.playSfx("click");
      this.panel = "ddz";
      this.waitGame = "ddz";
      this.waitingText = "";
      this.message = "";
      this.starting = "ddz_match";
      try {
        await this.send({ type: "ddz_match" });
      } catch (error) {
        this.starting = "";
        this.note(error.message, true);
      }
    },

    async ddzAct(payload) {
      await this.send(payload);
    },

    async ddzBid(score) {
      this.ddzSelection = [];
      try {
        await this.ddzAct({ type: "ddz_bid", score });
        this.playSfx("chip");
      } catch (error) {
        this.note(error.message, true);
      }
    },

    async ddzPlay() {
      if (!this.ddzSelection.length) {
        this.note("先点手牌选牌", true);
        return;
      }
      const cards = this.ddzSelection.slice();
      try {
        await this.ddzAct({ type: "ddz_play", cards });
        this.ddzSelection = [];
        this.playSfx("play");
      } catch (error) {
        this.note(error.message, true);
      }
    },

    async ddzPass() {
      this.ddzSelection = [];
      try {
        await this.ddzAct({ type: "ddz_pass" });
        this.playSfx("pass");
      } catch (error) {
        this.note(error.message, true);
      }
    },

    async ddzHint() {
      try {
        await this.send({ type: "ddz_hint" });
        this.playSfx("click");
      } catch (error) {
        this.note(error.message, true);
      }
    },

    ddzToggle(card) {
      if (!this.ddz || this.ddz.phase !== "playing" || !this.ddz.you.is_turn) return;
      const index = this.ddzSelection.indexOf(card);
      if (index >= 0) this.ddzSelection.splice(index, 1);
      else this.ddzSelection.push(card);
      this.playSfx("select");
    },

    ddzClear() {
      if (this.ddzSelection.length) this.playSfx("click");
      this.ddzSelection = [];
    },

    ddzIsBottomCard(card) {
      const game = this.ddz;
      if (!game || !game.you.is_landlord || game.bottom_hidden) return false;
      return game.bottom.includes(card);
    },

    // 只有焦点不在输入框、也没有按着修饰键时才算快捷键。
    onDdzKeydown(event) {
      if (this.quickPanelOpen) {
        if (event.key === "Escape") {
          event.preventDefault();
          this.closeQuickPanel();
        }
        return;
      }
      if (this.friendModalOpen) {
        if (event.key === "Escape") {
          event.preventDefault();
          this.closeFriendModal();
        }
        return;
      }
      if (this.rulesOpen) {
        if (event.key === "Escape") {
          event.preventDefault();
          this.closeRules();
        }
        return;
      }
      if (this.soundPanelOpen && event.key === "Escape") {
        event.preventDefault();
        this.soundPanelOpen = false;
        return;
      }
      const game = this.ddz;
      if (this.panel !== "ddz" || !game || game.phase !== "playing") return;
      const target = event.target;
      const tag = target && target.tagName ? target.tagName.toLowerCase() : "";
      if (tag === "input" || tag === "textarea" || tag === "select" || (target && target.isContentEditable)) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;

      if (event.key === "Enter") {
        // 焦点在别的按钮上时，让 Enter 照常点那个按钮。
        if (tag === "button" && !target.classList.contains("ddz-card")) return;
        if (!game.you.is_turn || !this.ddzPreview || !this.ddzPreview.ok) return;
        event.preventDefault();
        this.ddzPlay();
      } else if (event.key === "h" || event.key === "H") {
        if (!game.you.is_turn || event.repeat) return;
        event.preventDefault();
        this.ddzHint();
      } else if (event.key === "p" || event.key === "P") {
        if (!game.you.is_turn || !game.top || event.repeat) return;
        event.preventDefault();
        this.ddzPass();
      } else if (event.key === "Escape") {
        if (!this.ddzSelection.length) return;
        event.preventDefault();
        this.ddzClear();
      }
    },

    leaveDdz() {
      this.clearDdzBoom();
      this.clearQuickFeed("ddz");
      this.friendModalOpen = false;
      this.friendRoomError = "";
      this.ddz = null;
      this.ddzSelection = [];
      this.rematchWaiting = false;
      this.starting = "";
      this.waitingText = "";
      this.note("");
      this.panel = "ddz";
    },

    leavePoker() {
      this.clearQuickFeed("poker");
      this.friendModalOpen = false;
      this.friendRoomError = "";
      this.game = null;
      this.rematchWaiting = false;
      this.starting = "";
      this.waitingText = "";
      this.note("");
      this.panel = "poker";
    },

    // 打完一局之后一键再来。人机局自己说了算，匹配局要大家都点头。
    async rematchDdz() {
      this.ddzSelection = [];
      this.ddzHintOptions = [];
      try {
        this.rematchWaiting = true;
        this.note(this.ddz && this.ddz.mode === "match" ? "已点头，等其他人…" : "正在开新的一局…");
        await this.send({ type: "ddz_rematch" });
      } catch (error) {
        this.rematchWaiting = false;
        this.note(error.message, true);
      }
    },

    async rematchPoker() {
      try {
        this.rematchWaiting = true;
        this.note(this.game && this.game.mode === "match" ? "已点头，等对面…" : "正在开新的一局…");
        await this.send({ type: "rematch" });
      } catch (error) {
        this.rematchWaiting = false;
        this.note(error.message, true);
      }
    },

    async act(payload) {
      await this.send(payload);
    },

    async startSolo() {
      if (!this.requireLogin() || this.starting) return;
      this.soundPanelOpen = false;
      this.friendModalOpen = false;
      this.quickPanelOpen = false;
      this.playSfx("click");
      this.panel = "poker";
      this.message = "";
      this.waitingText = "";
      this.starting = "poker_solo";
      try {
        await this.send({ type: "start_solo" });
      } catch (error) {
        this.starting = "";
        this.note(error.message, true);
      }
    },

    async startMatch() {
      if (!this.requireLogin() || this.starting) return;
      this.soundPanelOpen = false;
      this.friendModalOpen = false;
      this.quickPanelOpen = false;
      this.playSfx("click");
      this.panel = "poker";
      this.waitGame = "poker";
      this.message = "";
      this.waitingText = "";
      this.starting = "poker_match";
      try {
        await this.send({ type: "start_match" });
      } catch (error) {
        this.starting = "";
        this.note(error.message, true);
      }
    },

    async cancelMatch() {
      try {
        await this.send({ type: this.waitGame === "ddz" ? "ddz_cancel_match" : "cancel_match" });
        this.playSfx("click");
      } catch (error) {
        this.note(error.message, true);
      }
    },

    async drawCard() {
      try {
        await this.act({ type: "draw" });
      } catch (error) {
        this.note(error.message, true);
      }
    },

    async playCard(card) {
      try {
        await this.act({ type: "play", card });
        this.playSfx("play");
      } catch (error) {
        this.note(error.message, true);
      }
    },

    async surrender(kind) {
      if (kind === "ddz") {
        if (!this.ddz || this.ddz.phase === "finished") {
          this.note("当前没有进行中的斗地主", true);
          return;
        }
        if (!window.confirm("确定认输？这一局会记为失败。")) return;
        try {
          this.ddzSelection = [];
          await this.ddzAct({ type: "ddz_surrender" });
        } catch (error) {
          this.note(error.message, true);
        }
        return;
      }
      if (!this.game || this.game.status !== "playing") {
        this.note("当前没有进行中的抽牌比点对局", true);
        return;
      }
      if (!window.confirm("确定投降？这局会记为失败。")) return;
      try {
        await this.act({ type: "surrender" });
      } catch (error) {
        this.note(error.message, true);
      }
    },

    loreName(name) {
      if (name === "电脑") return "灰烬看守";
      if (name === "游客") return "无名旅人";
      return name;
    },
    loreLine(line) {
      return String(line).replaceAll("电脑", "灰烬看守").replaceAll("游客", "无名旅人");
    },
    suitSymbol(suit) {
      return SUIT[suit] || suit;
    },
    rankOf(card) {
      return card.slice(1);
    },
    isRed(card) {
      return card[0] === "H" || card[0] === "D";
    },
    point(card) {
      const rank = card.slice(1);
      const named = { J: 11, Q: 12, K: 13, A: 14 };
      return named[rank] || Number(rank);
    },
  },
}).mount("#app");
