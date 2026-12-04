/* AXIOM frontend — plain JavaScript, no build step. */
(function () {
  "use strict";

  // ---------------------------------------------------------------- i18n --
  const T = {
    en: {
      tagline: "Understand the Why.",
      eyebrow: "Class 10 maths · Understand the Why.",
      headline: "Find the line where your thinking slipped.",
      lede: "Upload a photo of the question and your working. AXIOM checks every step, circles the first one that went wrong, and helps you fix it yourself — without handing you the answer.",
      how1: "<b>Reads</b> your handwriting (vision AI) — and lets you correct it.",
      how2: "<b>Checks</b> each step exactly with a computer algebra system — no guessing.",
      how3: "<b>Teaches</b> with the smallest useful hint, and changes approach if you're stuck.",
      uploadTitle: "Your notebook page", dropMain: "Drop a photo here, or tap to choose",
      dropSub: "One photo with the question and your working — or two photos (question first). JPG, PNG or WEBP, up to 8 MB.",
      tip1: "Good light, page flat, whole working in frame.", tip2: "Write one step per line.",
      readBtn: "Read my work", typeBtn: "Type it instead", demosTitle: "Try a demonstration",
      demosSub: "Seeded, pre-transcribed sample attempts, so they work without an API key. The diagnosis and tutoring run live through the real engine.",
      reviewTitle: "Check what I read",
      reviewSub: "I copy your work exactly — mistakes included. Fix anything I misread before I check it. Highlighted lines were hard to read.",
      qLabel: "Question (equation or expression)", taskSolve: "Solve", taskSimplify: "Simplify / expand", taskEvaluate: "Evaluate",
      linesLabel: "Your working, one line each", addLine: "+ Add a line",
      syntaxHelp: "Type maths like: <code>3(x+2)</code> · <code>x^2</code> · <code>(2x)/3</code> · <code>sqrt(5)</code> · <code>x = 2 or x = 3</code>",
      diagnoseBtn: "Looks right — find my mistake", back: "Back", editWork: "Edit my work", newProblem: "New problem",
      teacherView: "Teacher view", hideTeacher: "Hide teacher view", send: "Send", anotherHint: "Another hint",
      simpler: "Explain more simply", confused: "I'm confused", retry: "Try again",
      scriptLabel: "Demo script — tap to send the next student reply:",
      foot: "AXIOM — Understand the Why. Reads with a vision model, checks with SymPy, and never decides correctness with an LLM.",
      visionOn: "Photo reading: {p}", visionOff: "Photo reading off — type or use demos",
      reading: "Reading your handwriting…", checking: "Checking every step…",
      yourAnswer: "Your answer", rewrite: "Rewrite line {k}", rewriteNew: "Rewrite your new line",
      nextLine: "Write the next line (or your final answer)", orRewrite: "…or rewrite line {k} directly",
      question: "Question", demoTag: "Demonstration · pre-transcribed", student: "Student",
      conf: "{n}% sure", crossed: "Crossed out", remove: "Remove line", markCrossed: "Mark as crossed out",
      noPhoto: "No photo — typed working.", sourceDemo: "Demo sample", sourceAi: "Read by AI", sourceTyped: "Typed",
      needQ: "Add the question's equation or expression.", needLines: "Add at least one line of working.",
      fixFirst: "Line {n} couldn't be read — fix it or mark it crossed out.",
      tooMany: "Please choose at most two photos.", summaryOk: "Understanding verified", summaryNot: "Needs more practice",
      sError: "What went wrong", sRule: "Rule to remember", sHints: "Hint level needed", sWrong: "Wrong attempts", sProfile: "Learning pattern",
      profiles: { quick: "Fixed it quickly", steady: "Steady progress", needed_support: "Needed more support", correct_first_time: "Correct first time" },
      langNote: "Tutor replies will now be in English.",
      tSteps: "Step-by-step check", tLine: "#", tText: "Line", tStatus: "Status", tRule: "Transformation / error", tSol: "Solutions", tConf: "Read conf.",
      tDiag: "Diagnosis", tType: "Error type", tCat: "Category", tConfD: "Confidence", tEvidence: "Evidence", tTrue: "Correct answer", tAlt: "Other fits",
      tStats: "Learner signals", tLog: "Strategy log", tNone: "No error found",
      stepNames: { given: "given", valid: "valid", first_error: "FIRST ERROR", carried_forward: "follows from error", independent_error: "2nd error", unreadable: "unreadable", unverified: "not checked", skipped: "crossed out" },
      levelNames: { point: "hint · point", probe: "hint · probe", concept: "hint · new explanation", scaffold: "hint · fill the blank", show_step: "shows one step", next_step: "hint", check_trap: "same slip spotted", check_retry: "second try" },
      tutorName: "AXIOM",
      tooFast: "Too many requests — please wait a minute and try again.",
      genericError: "Something went wrong. Please try again.",
      offline: "Can't reach the AXIOM server. Check that it is running and try again.",
      lineN: "Line {n}", hiddenUntilEnd: "shown when the lesson ends",
      privacy: "Your photo is sent once to the configured AI provider ({p}) to read it. AXIOM does not store photos.",
      privacyOff: "Photos are only used to read your working and are never stored by AXIOM.",
      readingSlow: "Reading handwriting usually takes 5–20 seconds…",
      notConfigured: "Photo reading isn't set up on this server (no API key). You can type your working instead — I'll still check every step.",
      openDemo: "Open walkthrough →",
      crossOut: "Cross out",
      choosePrompt: "Choose an option",
      stuckLabel: "Stuck?",
      stepOf: "Demo script · step {i} of {n}:",
      hintProgress: "{l} / 5",
      firstSlip: "First slip",
      fullNotebook: "Full page ↑",
      pinnedLine: "Line {n}",
      pinnedCheck: "Check question",
      nbPromptError: "Line {n} is circled — fix this step in the tutor.",
      nbPromptFixed: "Line {n} repaired — continue to the final answer.",
      nbPromptDone: "Problem solved and verified.",
      nbPromptFinished: "Session complete.",
      nbPromptValid: "Every step looks valid.",
      tutorHeading: "Tutor workspace",
      checkConf: "Check · {n}%",
      phases: { TUTORING: "Repairing line", FINISHING: "Finishing steps", CHECK: "Understanding check", DONE: "Completed", HANDOFF: "Review with teacher" },
      teacherLocked: "Answers and step solutions stay hidden until this lesson finishes.",
      categories: { careless: "Careless slip", conceptual: "Conceptual gap" },
      statLabels: { max_level: "Max hint level", probes_right: "Probes right", probes_wrong: "Probes wrong", wrong_rewrites: "Wrong rewrites", same_error_repeats: "Same error repeated", confusion_signals: "Confusion signals", level_at_fix: "Level at fix", check_attempts: "Check attempts" },
      aiCrossedNote: "The AI thinks this line is crossed out — untick if it isn't",
      practiceBtn: "Practise this mistake (3 questions)",
      practiceTitle: "Practise this mistake",
      practiceSub: "Three quick questions targeting the same trap — alternating similar and twist problems.",
      practiceStep: "Question {i} of {n}",
      practiceAgain: "Try 3 more",
      backToSession: "Back to session",
      practiceScoreTitle: "Practice complete · {score}",
    },
    hi: {
      tagline: "क्यों को समझें।",
      eyebrow: "कक्षा 10 गणित · क्यों को समझें।",
      headline: "वह पंक्ति ढूँढिए जहाँ आपकी सोच फिसली।",
      lede: "प्रश्न और अपने हल की फ़ोटो अपलोड कीजिए। AXIOM हर चरण जाँचता है, पहली गलत पंक्ति को घेरता है, और आपको खुद उसे ठीक करने में मदद करता है — उत्तर सीधे बताए बिना।",
      how1: "आपकी लिखावट <b>पढ़ता है</b> (विज़न AI) — और आप उसे सुधार सकते हैं।",
      how2: "हर चरण कंप्यूटर बीजगणित से <b>सटीक जाँचता है</b> — कोई अनुमान नहीं।",
      how3: "सबसे छोटे उपयोगी संकेत से <b>सिखाता है</b>, और अटकने पर तरीका बदलता है।",
      uploadTitle: "आपकी कॉपी का पन्ना", dropMain: "फ़ोटो यहाँ छोड़िए, या चुनने के लिए टैप कीजिए",
      dropSub: "प्रश्न और हल वाली एक फ़ोटो — या दो फ़ोटो (पहले प्रश्न)। JPG, PNG या WEBP, 8 MB तक।",
      tip1: "अच्छी रोशनी, पन्ना सीधा, पूरा हल फ़्रेम में।", tip2: "हर पंक्ति में एक चरण लिखिए।",
      readBtn: "मेरा हल पढ़ो", typeBtn: "टाइप करके दें", demosTitle: "एक प्रदर्शन देखिए",
      demosSub: "पहले से लिखे नमूना हल, ताकि API key के बिना भी चलें। जाँच और पढ़ाई असली इंजन से चलती है।",
      reviewTitle: "जाँचिए मैंने क्या पढ़ा",
      reviewSub: "मैं आपका हल हूबहू लिखता हूँ — गलतियों समेत। जाँच से पहले जो गलत पढ़ा हो उसे ठीक कीजिए। हाइलाइट पंक्तियाँ पढ़ना कठिन था।",
      qLabel: "प्रश्न (समीकरण या व्यंजक)", taskSolve: "हल करें", taskSimplify: "सरल / विस्तार", taskEvaluate: "मान निकालें",
      linesLabel: "आपका हल, हर पंक्ति अलग", addLine: "+ पंक्ति जोड़ें",
      syntaxHelp: "ऐसे लिखिए: <code>3(x+2)</code> · <code>x^2</code> · <code>(2x)/3</code> · <code>sqrt(5)</code> · <code>x = 2 or x = 3</code>",
      diagnoseBtn: "सही है — मेरी गलती ढूँढो", back: "वापस", editWork: "मेरा हल बदलें", newProblem: "नया प्रश्न",
      teacherView: "शिक्षक दृश्य", hideTeacher: "शिक्षक दृश्य छिपाएँ", send: "भेजें", anotherHint: "एक और संकेत",
      simpler: "और आसान समझाइए", confused: "समझ नहीं आया", retry: "फिर से कोशिश",
      scriptLabel: "डेमो स्क्रिप्ट — छात्र का अगला उत्तर भेजने के लिए टैप करें:",
      foot: "AXIOM — क्यों को समझें। विज़न मॉडल से पढ़ता है, SymPy से जाँचता है, और सही-गलत का फ़ैसला कभी LLM से नहीं करवाता।",
      visionOn: "फ़ोटो पढ़ना: {p}", visionOff: "फ़ोटो पढ़ना बंद — टाइप करें या डेमो देखें",
      reading: "आपकी लिखावट पढ़ रहा हूँ…", checking: "हर चरण जाँच रहा हूँ…",
      yourAnswer: "आपका उत्तर", rewrite: "पंक्ति {k} दोबारा लिखिए", rewriteNew: "अपनी नई पंक्ति दोबारा लिखिए",
      nextLine: "अगली पंक्ति (या अंतिम उत्तर) लिखिए", orRewrite: "…या सीधे पंक्ति {k} दोबारा लिखिए",
      question: "प्रश्न", demoTag: "प्रदर्शन · पहले से लिखा", student: "छात्र",
      conf: "{n}% निश्चित", crossed: "कटा हुआ", remove: "पंक्ति हटाएँ", markCrossed: "कटा हुआ चिह्नित करें",
      noPhoto: "कोई फ़ोटो नहीं — टाइप किया हल।", sourceDemo: "डेमो नमूना", sourceAi: "AI ने पढ़ा", sourceTyped: "टाइप किया",
      needQ: "प्रश्न का समीकरण या व्यंजक जोड़िए।", needLines: "हल की कम से कम एक पंक्ति जोड़िए।",
      fixFirst: "पंक्ति {n} पढ़ी नहीं जा सकी — उसे ठीक कीजिए या कटा हुआ चिह्नित कीजिए।",
      tooMany: "अधिकतम दो फ़ोटो चुनिए।", summaryOk: "समझ की पुष्टि हुई", summaryNot: "और अभ्यास चाहिए",
      sError: "क्या गलत हुआ", sRule: "याद रखने का नियम", sHints: "ज़रूरी संकेत स्तर", sWrong: "गलत प्रयास", sProfile: "सीखने का ढंग",
      profiles: { quick: "जल्दी ठीक किया", steady: "लगातार प्रगति", needed_support: "ज़्यादा मदद लगी", correct_first_time: "पहली बार में सही" },
      langNote: "अब शिक्षक हिंदी में जवाब देगा।",
      tSteps: "चरण-दर-चरण जाँच", tLine: "#", tText: "पंक्ति", tStatus: "स्थिति", tRule: "रूपांतरण / गलती", tSol: "हल", tConf: "पढ़ने का भरोसा",
      tDiag: "निदान", tType: "गलती का प्रकार", tCat: "श्रेणी", tConfD: "भरोसा", tEvidence: "प्रमाण", tTrue: "सही उत्तर", tAlt: "अन्य संभावनाएँ",
      tStats: "छात्र के संकेत", tLog: "रणनीति लॉग", tNone: "कोई गलती नहीं मिली",
      stepNames: { given: "दिया गया", valid: "मान्य", first_error: "पहली गलती", carried_forward: "गलती से आगे", independent_error: "दूसरी गलती", unreadable: "अपठनीय", unverified: "जाँचा नहीं", skipped: "कटा हुआ" },
      levelNames: { point: "संकेत · इशारा", probe: "संकेत · छोटा प्रश्न", concept: "संकेत · नई व्याख्या", scaffold: "संकेत · खाली भरें", show_step: "एक चरण दिखाया", next_step: "संकेत", check_trap: "वही गलती पकड़ी", check_retry: "दूसरा प्रयास" },
      tutorName: "AXIOM",
      tooFast: "बहुत ज़्यादा अनुरोध — एक मिनट रुककर फिर कोशिश कीजिए।",
      genericError: "कुछ गड़बड़ हुई। कृपया फिर कोशिश कीजिए।",
      offline: "AXIOM सर्वर से संपर्क नहीं हो पा रहा। देखिए कि वह चल रहा है, फिर कोशिश कीजिए।",
      lineN: "पंक्ति {n}", hiddenUntilEnd: "पाठ खत्म होने पर दिखेगा",
      privacy: "आपकी फ़ोटो पढ़ने के लिए एक बार चुने गए AI प्रदाता ({p}) को भेजी जाती है। AXIOM फ़ोटो संग्रहीत नहीं करता।",
      privacyOff: "फ़ोटो केवल आपका हल पढ़ने के लिए उपयोग होती हैं और AXIOM उन्हें कभी संग्रहीत नहीं करता।",
      readingSlow: "लिखावट पढ़ने में आमतौर पर 5–20 सेकंड लगते हैं…",
      notConfigured: "इस सर्वर पर फ़ोटो पढ़ना चालू नहीं है (API key नहीं)। आप अपना हल टाइप कर सकते हैं — मैं फिर भी हर चरण जाँचूँगा।",
      openDemo: "अभ्यास खोलें →",
      crossOut: "काटें",
      choosePrompt: "एक विकल्प चुनिए",
      stuckLabel: "अटक गए?",
      stepOf: "डेमो स्क्रिप्ट · चरण {i} / {n}:",
      hintProgress: "{l} / 5",
      firstSlip: "पहली गलती",
      fullNotebook: "पूरा पन्ना ↑",
      pinnedLine: "पंक्ति {n}",
      pinnedCheck: "जाँच प्रश्न",
      nbPromptError: "पंक्ति {n} घेरी गई है — शिक्षक के साथ इसे सुधारें।",
      nbPromptFixed: "पंक्ति {n} ठीक हो गई — अब अंतिम उत्तर तक बढ़ें।",
      nbPromptDone: "हल पूरा और सत्यापित।",
      nbPromptFinished: "सत्र पूरा हुआ।",
      nbPromptValid: "हर चरण सही है।",
      tutorHeading: "शिक्षक कार्यक्षेत्र",
      checkConf: "जाँचें · {n}%",
      phases: { TUTORING: "पंक्ति सुधार", FINISHING: "आगे के चरण", CHECK: "समझ की जाँच", DONE: "पूर्ण हुआ", HANDOFF: "शिक्षक से चर्चा करें" },
      teacherLocked: "पाठ खत्म होने तक सही उत्तर और चरणों के हल छिपे रहते हैं।",
      categories: { careless: "लापरवाही की चूक", conceptual: "अवधारणा की कमी" },
      statLabels: { max_level: "अधिकतम संकेत स्तर", probes_right: "सही छोटे प्रश्न", probes_wrong: "गलत छोटे प्रश्न", wrong_rewrites: "गलत प्रयास", same_error_repeats: "वही गलती दोहराई", confusion_signals: "उलझन संकेत", level_at_fix: "सुधार पर स्तर", check_attempts: "जाँच प्रयास" },
      aiCrossedNote: "AI को लगता है यह पंक्ति कटी हुई है — अगर नहीं है तो हटाएँ",
      practiceBtn: "इस गलती का अभ्यास करें (3 प्रश्न)",
      practiceTitle: "इस गलती का अभ्यास",
      practiceSub: "इसी चूक पर आधारित तीन छोटे प्रश्न — मिलते-जुलते और थोड़ा अलग रूप बारी-बारी से।",
      practiceStep: "प्रश्न {i} / {n}",
      practiceAgain: "3 और प्रश्न करें",
      backToSession: "सत्र पर लौटें",
      practiceScoreTitle: "अभ्यास पूरा · {score}",
    },
  };

  const $ = (s) => document.querySelector(s);
  const state = {
    lang: localStorage.getItem("margin-lang") || "en",
    files: [], fileUrls: [], source: "typed", session: null, renderedTurns: 0,
    script: [], scriptIndex: 0, demoId: "", teacherOpen: false, vision: null, busy: false,
    practice: null, practiceReturnView: "tutor",
  };
  const t = (k, vars) => {
    let s = (T[state.lang] && T[state.lang][k]) || T.en[k] || k;
    if (vars && typeof s === "string") Object.keys(vars).forEach((v) => { s = s.replace("{" + v + "}", vars[v]); });
    return s;
  };

  function applyI18n() {
    document.documentElement.lang = state.lang;
    document.querySelectorAll("[data-i18n]").forEach((el) => { el.innerHTML = t(el.dataset.i18n); });
    document.querySelectorAll(".lang button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === state.lang)));
    renderVisionChip();
    document.querySelectorAll(".edit-line").forEach((li, idx) => {
      const inp = li.querySelector("input");
      if (inp) inp.setAttribute("aria-label", t("lineN", { n: idx + 1 }));
      const cross = li.querySelector(".cross");
      if (cross) {
        const on = !!li.dataset.crossed;
        cross.title = t("markCrossed");
        const txt = cross.querySelector(".cross-txt");
        if (txt) txt.textContent = on ? t("crossed") : t("crossOut");
      }
      const cNote = li.querySelector(".crossed-note");
      if (cNote) cNote.textContent = t("aiCrossedNote");
      const del = li.querySelector(".del");
      if (del) { del.title = t("remove"); del.setAttribute("aria-label", t("remove")); }
    });
    if (state.session) { renderNotebook(); renderComposer(); renderTeacher(); $("#teacher-toggle").textContent = state.teacherOpen ? t("hideTeacher") : t("teacherView"); }
    if (state.practice && !$("#view-practice").hidden) {
      api(`/api/practice/${state.practice.id}?lang=${state.lang}`).then((p) => { state.practice = p; renderPractice(); }).catch(() => {});
    }
  }

  // ---------------------------------------------------------------- utils --
  function show(view) {
    ["home", "review", "tutor", "practice"].forEach((v) => { $("#view-" + v).hidden = v !== view; });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  async function api(path, opts) {
    let res;
    try { res = await fetch(path, opts); }
    catch (e) { const err = new Error(t("offline")); err.status = 0; throw err; }
    let data = null;
    try { data = await res.json(); } catch (e) { /* ignore */ }
    if (!res.ok) {
      const d = data && data.detail;
      const msg = typeof d === "string" ? d : (d && d.message) || (res.status === 429 ? t("tooFast") : t("genericError"));
      const err = new Error(msg);
      err.status = res.status;
      err.lines = d && d.lines ? d.lines : null;
      throw err;
    }
    return data;
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }
  function md(text) {
    // protect maths, then light markdown
    const maths = [];
    let s = String(text || "").replace(/\$\$[\s\S]+?\$\$|\$[^$]+?\$/g, (m) => { maths.push(m); return "\u0000" + (maths.length - 1) + "\u0000"; });
    s = esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\*(.+?)\*/g, "<em>$1</em>").replace(/`([^`]+)`/g, "<code>$1</code>");
    return s.replace(/\u0000(\d+)\u0000/g, (_, i) => esc(maths[+i]));
  }
  function typeset(el) {
    if (window.renderMathInElement) {
      window.renderMathInElement(el, { delimiters: [{ left: "$$", right: "$$", display: true }, { left: "$", right: "$", display: false }], throwOnError: false });
    }
  }
  function mathSpan(text, cls) {
    const span = document.createElement("span");
    span.className = cls || "";
    if (window.MathText && window.katex) window.MathText.render(span, text); else span.textContent = text;
    return span;
  }
  function livePreview(input, target) {
    const update = () => {
      target.innerHTML = "";
      if (input.value.trim() && window.MathText) target.appendChild(mathSpan(input.value));
    };
    input.addEventListener("input", update);
    update();
  }

  // --------------------------------------------------------------- vision --
  function renderVisionChip() {
    const chip = $("#vision-chip");
    if (!state.vision) return;
    const providerName = { gemini: "Google Gemini", anthropic: "Anthropic Claude" }[state.vision.provider] || state.vision.provider;
    if (state.vision.configured) { chip.textContent = t("visionOn", { p: providerName }); chip.className = "chip ok"; chip.title = state.vision.model; }
    else { chip.textContent = t("visionOff"); chip.className = "chip off"; }
    $("#privacy-note").textContent = state.vision.configured ? t("privacy", { p: providerName }) : t("privacyOff");
  }

  // ----------------------------------------------------------------- home --
  function renderDemos(demos) {
    const grid = $("#demo-grid");
    grid.innerHTML = "";
    demos.forEach((d, i) => {
      const b = document.createElement("button");
      b.className = "demo"; b.type = "button";
      const badge = i < 2 ? String.fromCharCode(65 + i) : String(i + 1);
      const top = document.createElement("div"); top.className = "demo-top";
      top.innerHTML = `<span class="demo-badge">${badge}</span><span class="tag" data-i18n="demoTag">${esc(t("demoTag"))}</span>`;
      const who = document.createElement("span"); who.className = "who";
      who.innerHTML = `${esc(d.student)} — <em>${esc(d.title)}</em>`;
      const q = document.createElement("span"); q.className = "q";
      if (d.question && d.question_text && d.question_text.includes(":")) {
        const prefix = d.question_text.split(":")[0] + ":";
        const verb = document.createElement("span"); verb.className = "q-verb"; verb.textContent = prefix;
        q.appendChild(verb);
        q.appendChild(mathSpan(d.question));
      } else {
        q.textContent = d.question_text || d.question || "";
      }
      const sum = document.createElement("span"); sum.className = "sum"; sum.textContent = d.summary;
      const go = document.createElement("span"); go.className = "demo-go"; go.dataset.i18n = "openDemo"; go.textContent = t("openDemo");
      b.append(top, who, q, sum, go);
      b.addEventListener("click", () => startDemo(d));
      grid.appendChild(b);
    });
  }

  function setFiles(list) {
    const files = Array.from(list).filter((f) => /^image\//.test(f.type));
    const err = $("#upload-error");
    err.hidden = true;
    if (files.length > 2) { err.textContent = t("tooMany"); err.hidden = false; return; }
    state.fileUrls.forEach((u) => URL.revokeObjectURL(u));
    state.files = files; state.fileUrls = files.map((f) => URL.createObjectURL(f));
    const box = $("#previews");
    box.innerHTML = "";
    state.files.forEach((f, i) => {
      const d = document.createElement("div"); d.className = "thumb";
      d.innerHTML = `<img alt="" src="${state.fileUrls[i]}"><span>${esc(f.name)}</span><button type="button" aria-label="Remove">×</button>`;
      d.querySelector("button").addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); const nf = state.files.slice(); nf.splice(i, 1); setFiles(nf); });
      box.appendChild(d);
    });
    box.hidden = !files.length;
    $(".drop-empty").hidden = !!files.length;
    $("#read-btn").disabled = !files.length;
  }

  async function readPhotos(e) {
    e.preventDefault();
    if (!state.files.length || state.busy) return;
    const err = $("#upload-error"); err.hidden = true;
    const btn = $("#read-btn"); btn.disabled = true; btn.textContent = t("reading");
    $("#reading-status").hidden = false;
    const fd = new FormData();
    state.files.forEach((f) => fd.append("files", f));
    state.busy = true;
    try {
      const data = await api("/api/transcribe", { method: "POST", body: fd });
      state.source = "ai";
      openReview(data);
    } catch (ex) {
      if (ex.status === 503) { state.source = "typed"; openReview(null, t("notConfigured")); }
      else { err.textContent = ex.message; err.hidden = false; }
    } finally {
      state.busy = false; btn.disabled = !state.files.length; btn.textContent = t("readBtn");
      $("#reading-status").hidden = true;
    }
  }

  // --------------------------------------------------------------- review --
  function openReview(data, notice) {
    const reviewBox = $("#view-review .review");
    const photos = $("#review-photos");
    photos.innerHTML = "";
    if (state.fileUrls.length) {
      if (reviewBox) reviewBox.classList.remove("no-photos");
      state.fileUrls.forEach((u) => { const img = document.createElement("img"); img.src = u; img.alt = ""; photos.appendChild(img); });
    } else {
      if (reviewBox) reviewBox.classList.add("no-photos");
      photos.innerHTML = `<div class="empty">${esc(t("noPhoto"))}</div>`;
    }
    const notes = $("#ai-notes");
    const noteText = notice || (data && data.notes) || "";
    notes.textContent = noteText; notes.hidden = !noteText;
    $("#q-input").value = data ? (data.question_math || "") : "";
    const task = data && ["solve", "simplify", "evaluate"].includes(data.task) ? data.task : (data && data.task === "factorise" ? "simplify" : "solve");
    $("#task-select").value = task;
    $("#q-preview").innerHTML = "";
    const list = $("#edit-lines"); list.innerHTML = "";
    const lines = data && data.lines && data.lines.length ? data.lines : [{ text: "" }, { text: "" }, { text: "" }];
    lines.forEach((l) => addEditLine(l));
    $("#review-error").hidden = true;
    show("review");
    livePreview($("#q-input"), $("#q-preview"));
  }

  function addEditLine(l) {
    const li = document.createElement("li");
    const conf = typeof l.confidence === "number" ? l.confidence : 1;
    const low = conf < 0.75;
    const aiCrossed = state.source === "ai" && !!l.crossed_out;
    const pct = Math.round(conf * 100);
    const lineIdx = $("#edit-lines").children.length + 1;
    li.className = "edit-line" + (low ? " low" : "") + (l.crossed_out ? " crossed" : "") + (aiCrossed ? " ai-crossed" : "");
    li.dataset.conf = String(conf);
    li.dataset.crossed = l.crossed_out ? "1" : "";
    li.dataset.aiCrossed = aiCrossed ? "1" : "";
    const confLabel = state.source === "ai" ? esc(low ? t("checkConf", { n: pct }) : t("conf", { n: pct })) : "";
    const crossText = l.crossed_out ? t("crossed") : t("crossOut");
    const crossedNote = aiCrossed ? `<p class="crossed-note">${esc(t("aiCrossedNote"))}</p>` : "";
    li.innerHTML = `<input class="math-input" spellcheck="false" autocomplete="off" aria-label="${esc(t("lineN", { n: lineIdx }))}">
      <span class="line-tools">
        <button type="button" class="icon-btn cross" aria-pressed="${l.crossed_out ? "true" : "false"}" title="${esc(t("markCrossed"))}"><svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 8h12M5.2 5.2C5.7 3.9 7 3.2 8.4 3.4c1.4.2 2.4 1 2.4 2.1M10.8 10.8c-.4 1.3-1.7 2-3.2 1.8-1.4-.2-2.4-1-2.4-2.1" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg><span class="cross-txt">${esc(crossText)}</span></button>
        <button type="button" class="icon-btn del" title="${esc(t("remove"))}" aria-label="${esc(t("remove"))}">×</button>
      </span>
      <div class="edit-line-meta"><div class="preview-tex" aria-hidden="true"></div><span class="conf">${confLabel}</span></div>${crossedNote}`;
    const input = li.querySelector("input");
    input.value = l.text || "";
    input.addEventListener("input", () => {
      li.classList.remove("low", "bad");
      li.dataset.conf = "1";
      const confEl = li.querySelector(".conf");
      if (confEl && state.source === "ai") confEl.textContent = t("conf", { n: 100 });
    });
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); addEditLine({ text: "" }); } });
    li.querySelector(".del").addEventListener("click", () => li.remove());
    li.querySelector(".cross").addEventListener("click", (e) => {
      const on = !li.dataset.crossed;
      li.dataset.crossed = on ? "1" : "";
      li.classList.toggle("crossed", on);
      if (!on) {
        li.dataset.aiCrossed = "";
        li.classList.remove("ai-crossed");
        const cNote = li.querySelector(".crossed-note");
        if (cNote) cNote.remove();
      }
      e.currentTarget.setAttribute("aria-pressed", String(on));
      const txt = e.currentTarget.querySelector(".cross-txt");
      if (txt) txt.textContent = on ? t("crossed") : t("crossOut");
    });
    $("#edit-lines").appendChild(li);
    livePreview(input, li.querySelector(".preview-tex"));
    if (!l.text) input.focus();
  }

  async function diagnose() {
    const err = $("#review-error"); err.hidden = true;
    const question = $("#q-input").value.trim();
    const lines = Array.from(document.querySelectorAll(".edit-line")).map((li) => ({
      text: li.querySelector("input").value.trim(),
      // a line the student has seen and kept counts as confirmed by them
      confidence: 1, crossed_out: !!li.dataset.crossed,
    })).filter((l) => l.text);
    if (!question) { err.textContent = t("needQ"); err.hidden = false; return; }
    if (!lines.length) { err.textContent = t("needLines"); err.hidden = false; return; }
    const btn = $("#diagnose-btn"); btn.disabled = true; btn.textContent = t("checking");
    try {
      const s = await api("/api/sessions", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, task: $("#task-select").value, lines, lang: state.lang, source: state.source }) });
      state.script = []; state.demoId = "";
      startTutor(s);
    } catch (ex) {
      let msg = ex.message;
      if (ex.lines) {
        const items = Array.from(document.querySelectorAll(".edit-line")).filter((li) => li.querySelector("input").value.trim());
        ex.lines.forEach((p) => {
          msg += " " + (p.line === 0 ? t("question") : t("lineN", { n: p.line })) + ": " + p.reason + ".";
          const li = items[p.line - 1]; if (li) li.classList.add("low", "bad");
        });
      }
      err.textContent = msg; err.hidden = false;
    }
    finally { btn.disabled = false; btn.textContent = t("diagnoseBtn"); }
  }

  // ----------------------------------------------------------------- demo --
  async function startDemo(d) {
    state.fileUrls = []; state.files = [];
    show("tutor");
    $("#tutor-bar").hidden = true;
    $("#chat").innerHTML = `<div class="loading"><div class="skel-status"><div class="spinner small" aria-hidden="true"></div><span>${esc(t("checking"))}</span></div><div class="skel-line w-80"></div><div class="skel-line w-60"></div><div class="skel-line w-40"></div></div>`;
    try {
      const s = await api("/api/sessions", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source: "demo", demo_id: d.id, lang: state.lang }) });
      state.script = d.script || []; state.scriptIndex = 0; state.demoId = d.id;
      startTutor(s);
    } catch (ex) { $("#chat").innerHTML = `<p class="form-error">${esc(ex.message)}</p>`; }
  }

  // ---------------------------------------------------------------- tutor --
  function startTutor(s) {
    state.session = s; state.renderedTurns = 0;
    $("#chat").innerHTML = "";
    show("tutor");
    render();
    setTimeout(() => $("#answer-input").focus(), 50);
  }

  function render() {
    renderNotebook(); renderChat(); renderComposer(); renderTeacher();
  }

  function renderNotebook() {
    const s = state.session, nb = $("#notebook");
    const steps = {}; (s.teacher.steps || []).forEach((st) => { steps[st.index] = st; });
    nb.innerHTML = "";
    const head = document.createElement("div"); head.className = "nb-head";
    const q = document.createElement("div"); q.className = "nb-q";
    q.innerHTML = `<span class="label">${esc(t("question"))}</span>`;
    q.appendChild(mathSpan(s.question, "nb-qtex"));
    const tag = document.createElement("span"); tag.className = "source-tag";
    tag.textContent = s.source === "demo" ? t("sourceDemo") : s.source === "ai" ? t("sourceAi") : t("sourceTyped");
    head.append(q, tag);
    nb.appendChild(head);
    s.lines.forEach((l, i) => {
      const n = i + 1, st = steps[n] || {};
      const row = document.createElement("div");
      const cls = { valid: "valid", given: "valid", first_error: "error", carried_forward: "carried", independent_error: "independent", unreadable: "unreadable", skipped: "crossed" }[st.status] || "";
      row.className = "nb-line " + cls + (s.fixed[String(n)] ? " was-fixed" : "");
      row.innerHTML = `<span class="nb-num">${n}</span>`;
      row.appendChild(mathSpan(l.text, "nb-tex"));
      if (st.status === "first_error" && !s.fixed[String(n)]) {
        const flag = document.createElement("span"); flag.className = "nb-flag"; flag.textContent = t("firstSlip");
        row.appendChild(flag);
      }
      const mark = document.createElement("span"); mark.className = "nb-mark"; mark.setAttribute("aria-hidden", "true");
      mark.textContent = { valid: "✓", given: "✓", first_error: "✗", independent_error: "✗", carried_forward: "→" }[st.status] || "";
      row.appendChild(mark);
      row.setAttribute("aria-label", `${t("lineN", { n })}: ${l.text} — ${(t("stepNames")[st.status]) || ""}`);
      nb.appendChild(row);
      if (s.fixed[String(n)]) {
        const fix = document.createElement("div"); fix.className = "nb-fix";
        fix.append("✓ "); fix.appendChild(mathSpan(s.fixed[String(n)]));
        nb.appendChild(fix);
      }
    });
    (s.continued || []).forEach((txt) => {
      const fix = document.createElement("div"); fix.className = "nb-fix";
      fix.append("✓ "); fix.appendChild(mathSpan(txt));
      nb.appendChild(fix);
    });
    const k = s.wrong_line;
    const status = document.createElement("p");
    if (s.phase === "DONE") {
      status.className = "nb-status is-ok"; status.textContent = s.verified ? t("nbPromptDone") : t("nbPromptFinished");
    } else if (k > 0 && !s.fixed[String(k)]) {
      status.className = "nb-status is-error"; status.textContent = t("nbPromptError", { n: k });
    } else if (k > 0 && s.fixed[String(k)]) {
      status.className = "nb-status is-ok"; status.textContent = t("nbPromptFixed", { n: k });
    } else {
      status.className = "nb-status is-ok"; status.textContent = t("nbPromptValid");
    }
    nb.appendChild(status);

    const bar = $("#tutor-bar");
    if (bar) {
      bar.hidden = false;
      bar.innerHTML = "";
      const top = document.createElement("div"); top.className = "tutor-bar-top";
      const phaseCls = s.phase === "DONE" ? " is-done" : s.phase === "HANDOFF" ? " is-handoff" : "";
      const phaseTxt = (t("phases") && t("phases")[s.phase]) || s.phase;
      const progHtml = (s.level > 0 && (s.phase === "TUTORING" || s.phase === "HANDOFF"))
        ? `<span class="tutor-progress">${levelDots(s.level)}<span>${esc(t("hintProgress", { l: s.level }))}</span></span>` : "";
      top.innerHTML = `<span class="phase-pill${phaseCls}">${esc(phaseTxt)}</span>${progHtml}`;
      bar.appendChild(top);

      const pin = document.createElement("div");
      const isFixedState = !(k > 0 && !s.fixed[String(k)] && s.lines[k - 1]);
      pin.className = "tutor-bar-pin" + (isFixedState ? " is-fixed" : "");
      const work = document.createElement("div"); work.className = "tutor-bar-pin-work";
      const pTag = document.createElement("span"); pTag.className = "pin-tag";
      let pMath = s.question;
      if (k > 0 && !s.fixed[String(k)] && s.lines[k - 1]) {
        pTag.textContent = t("pinnedLine", { n: k }) + ":";
        pMath = s.lines[k - 1].text;
      } else if ((s.continued && s.continued.length) || (k > 0 && s.fixed[String(k)])) {
        pTag.textContent = t("pinnedLine", { n: k > 0 ? k : 1 }) + ":";
        pMath = (s.continued && s.continued.length) ? s.continued[s.continued.length - 1] : s.fixed[String(k)];
      } else {
        pTag.textContent = t("question") + ":";
      }
      work.append(pTag, mathSpan(pMath, "pin-math"));
      const jump = document.createElement("a"); jump.className = "jump-nb"; jump.href = "#notebook"; jump.textContent = t("fullNotebook");
      pin.append(work, jump);
      bar.appendChild(pin);
    }
  }

  function levelDots(level) {
    let h = '<span class="lvl" aria-hidden="true">';
    for (let i = 1; i <= 5; i++) h += `<i class="${i <= level ? "on" : ""}"></i>`;
    return h + "</span>";
  }

  function visualHtml(v) {
    if (!v) return "";
    const cap = v.caption ? `<div class="cap">${esc(v.caption)}</div>` : "";
    if (v.type === "balance") {
      return `<div class="visual balance"><div class="pans"><div class="pan">$${esc(MathText.convert(v.left))}$<span class="op">${esc(v.op)}</span></div><div class="pan">$${esc(MathText.convert(v.right))}$<span class="op">${esc(v.op)}</span></div></div><div class="beam"></div><div class="post"></div><div class="fulcrum"></div><div class="base"></div>${cap}</div>`;
    }
    if (v.type === "area_square") {
      const a = esc(v.a), b = esc(v.b);
      return `<div class="visual"><div class="area"><div class="a2">$${a}^2$</div><div class="ab">$${a}\\cdot ${b}$</div><div class="ab">$${a}\\cdot ${b}$</div><div class="b2">$${b}^2$</div></div><div class="cap">$(${a}+${b})^2 = ${a}^2 + 2\\cdot ${a}\\cdot ${b} + ${b}^2$</div></div>`;
    }
    if (v.type === "substitute") {
      return `<div class="visual"><table class="subst">${v.rows.map((r) => {
        const res = String(r[1] || "");
        const cls = res.includes("✓") ? "is-ok" : res.includes("✗") ? "is-bad" : "";
        return `<tr class="${cls}"><td>${esc(r[0])}</td><td>=</td><td>${esc(res)}</td></tr>`;
      }).join("")}</table></div>`;
    }
    if (v.type === "groups") {
      return `<div class="visual"><div class="groups">${Array.from({ length: v.count }, () => `<div>$${esc(MathText.convert(v.item))}$</div>`).join("")}</div></div>`;
    }
    if (v.type === "fraction_bars") {
      return `<div class="visual bars">${v.parts.map((p) => `<div class="bar">${"<span></span>".repeat(p)}</div>`).join("")}<div class="cap">½ + ½ = 1</div></div>`;
    }
    return "";
  }

  function summaryHtml(sm) {
    const ok = sm.verified === true;
    const rows = [];
    if (sm.error) rows.push([t("sError"), esc(sm.error)]);
    if (sm.rule) rows.push([t("sRule"), esc(sm.rule)]);
    rows.push([t("sHints"), `${sm.hint_levels_used} / 5`]);
    rows.push([t("sWrong"), String(sm.wrong_rewrites)]);
    rows.push([t("sProfile"), esc(t("profiles")[sm.profile] || sm.profile)]);
    return `<div class="summary ${ok ? "ok" : "not"}"><h4>${ok ? "✓ " + esc(t("summaryOk")) : esc(t("summaryNot"))}</h4><dl>${rows.map((r) => `<dt>${r[0]}</dt><dd>${r[1]}</dd>`).join("")}</dl></div>`;
  }

  function renderChat() {
    const s = state.session, chat = $("#chat");
    const loader = chat.querySelector(".loading, .typing-wrap"); if (loader) loader.remove();
    for (let i = state.renderedTurns; i < s.turns.length; i++) {
      const turn = s.turns[i];
      const div = document.createElement("div");
      if (turn.role === "student") {
        div.className = "msg student";
        if (/[=0-9^()]/.test(turn.text) && !/[A-Za-z]{4,}/.test(turn.text)) div.appendChild(mathSpan(turn.text)); else div.textContent = turn.text;
      } else {
        div.className = "msg tutor kind-" + turn.kind;
        const lvlTxt = turn.level ? `${levelDots(turn.level)}<span>${esc(t("hintProgress", { l: turn.level }))}</span> · ` : "";
        const meta = turn.strategy ? `<div class="meta">${lvlTxt}${esc((t("levelNames")[turn.strategy]) || turn.strategy)}</div>` : "";
        const body = turn.kind === "summary" ? summaryHtml(turn.summary) : `<div class="bubble">${md(turn.text)}</div>`;
        div.innerHTML = meta + body + visualHtml(turn.visual);
        typeset(div);
      }
      chat.appendChild(div);
    }
    state.renderedTurns = s.turns.length;
    requestAnimationFrame(() => { chat.scrollTop = chat.scrollHeight; });
  }

  function renderComposer() {
    const s = state.session; if (!s) return;
    const choices = $("#choices"), form = $("#answer-form"), label = $("#answer-label");
    choices.innerHTML = ""; choices.hidden = true;
    const k = s.wrong_line;
    let opts = null, lbl = "", kind = "line";
    if (s.awaiting === "probe") {
      if (s.probe.kind === "choice") { opts = s.probe.options; kind = "line"; lbl = k > 0 ? t("orRewrite", { k }) : t("rewriteNew"); }
      else { kind = "probe_answer"; lbl = t("yourAnswer"); }
    } else if (s.awaiting === "check") {
      kind = "check_answer"; lbl = t("yourAnswer");
      if (s.check && s.check.kind === "choice") opts = s.check.options;
    } else if (s.awaiting === "line") {
      lbl = s.phase === "FINISHING" ? t("nextLine") : (k > 0 ? t("rewrite", { k }) : t("rewriteNew"));
    }
    form.dataset.kind = kind;
    label.textContent = lbl;
    form.hidden = s.awaiting === "none" || (s.awaiting === "check" && !!opts);
    form.classList.toggle("has-choices", !!opts && !form.hidden);
    if (opts) {
      choices.hidden = false;
      const head = document.createElement("div"); head.className = "choices-head"; head.textContent = t("choosePrompt");
      choices.appendChild(head);
      opts.forEach((o, i) => {
        const b = document.createElement("button"); b.type = "button"; b.className = "choice";
        b.innerHTML = `<span class="choice-key" aria-hidden="true">${String.fromCharCode(65 + i)}</span><span class="choice-body">${md(o)}</span>`;
        typeset(b);
        b.addEventListener("click", () => send({ type: s.awaiting === "check" ? "check_answer" : "probe_answer", option: i }));
        choices.appendChild(b);
      });
    }
    const tutoring = s.phase === "TUTORING" || s.phase === "FINISHING";
    const helpersBox = $("#helpers");
    if (helpersBox) helpersBox.hidden = !(tutoring || s.phase === "HANDOFF");
    document.querySelectorAll("#helpers [data-event]").forEach((b) => {
      if (b.dataset.event === "retry") {
        b.hidden = s.phase !== "HANDOFF";
        b.classList.toggle("primary-retry", s.phase === "HANDOFF");
      } else {
        b.hidden = !tutoring;
      }
    });
    $("#composer").hidden = s.phase === "DONE";
    const postActions = $("#post-actions");
    const practiceBtn = $("#practice-btn");
    const canPractice = s.phase === "DONE" && !!(s.teacher && s.teacher.first_error);
    if (practiceBtn) practiceBtn.hidden = !canPractice;
    if (postActions) postActions.hidden = !canPractice;
    // demo script
    const scr = $("#script");
    const next = state.script[state.scriptIndex];
    scr.hidden = !next || s.phase === "DONE";
    if (next) {
      const sLbl = $("#script-label");
      if (sLbl) sLbl.textContent = t("stepOf", { i: state.scriptIndex + 1, n: state.script.length });
      const btn = $("#script-next");
      btn.innerHTML = "";
      const text = next.label || next.text || next.type;
      if (next.text) btn.appendChild(mathSpan(next.text)); else btn.textContent = text;
    }
  }

  function renderTeacher() {
    const s = state.session, box = $("#teacher");
    box.hidden = !state.teacherOpen;
    if (!state.teacherOpen || !s) return;
    const tv = s.teacher, names = t("stepNames");
    let h = tv.answers_hidden ? `<div class="teacher-lock">${esc(t("teacherLocked"))}</div>` : "";
    h += `<h2>${esc(t("tSteps"))}</h2><div class="table-scroll" tabindex="0" role="region" aria-label="${esc(t("tSteps"))}"><table><thead><tr><th>${esc(t("tLine"))}</th><th>${esc(t("tText"))}</th><th>${esc(t("tStatus"))}</th><th>${esc(t("tRule"))}</th><th>${esc(t("tSol"))}</th></tr></thead><tbody>`;
    tv.steps.forEach((st) => {
      h += `<tr><td>${st.index}</td><td><code>${esc(st.text)}</code></td><td><span class="st-pill st-${esc(st.status)}">${esc(names[st.status] || st.status)}</span></td><td>${esc(st.rule || st.note || "")}</td><td>${st.solutions ? "$" + esc(st.solutions) + "$" : ""}</td></tr>`;
    });
    h += "</tbody></table></div>";
    h += `<h2>${esc(t("tDiag"))}</h2>`;
    const fe = tv.first_error;
    const cats = t("categories") || {};
    if (fe) {
      const evItems = Object.entries(fe.evidence || {}).filter(([k]) => !/tex|expected|test_|prev_line|path/.test(k));
      const evHtml = evItems.length ? `<div class="ev-chips">${evItems.map(([k, v]) => `<span class="ev-chip">${esc(k)}: ${esc(v)}</span>`).join("")}</div>` : "—";
      const catLabel = cats[fe.category] || fe.category;
      const curCat = tv.current_error && tv.current_error.category !== fe.category && tv.current_error.type === fe.type
        ? ` → <span class="t-badge ${esc(tv.current_error.category)}">${esc(cats[tv.current_error.category] || tv.current_error.category)}</span>` : "";
      h += `<dl><dt>${esc(t("tType"))}</dt><dd><strong>${esc(fe.label)}</strong> <code>${esc(fe.type)}</code></dd>
        <dt>${esc(t("tCat"))}</dt><dd><span class="t-badge ${esc(fe.category)}">${esc(catLabel)}</span>${curCat}</dd>
        <dt>${esc(t("tConfD"))}</dt><dd><span class="t-badge">${esc(fe.confidence)}</span></dd>
        <dt>${esc(t("tEvidence"))}</dt><dd>${evHtml}</dd>
        ${fe.alternatives && fe.alternatives.length ? `<dt>${esc(t("tAlt"))}</dt><dd>${esc(fe.alternatives.join(", "))}</dd>` : ""}
        <dt>${esc(t("tTrue"))}</dt><dd>${tv.answers_hidden ? `<span class="t-badge">${esc(t("hiddenUntilEnd"))}</span>` : "$" + esc(tv.true_answer) + "$"}</dd></dl>`;
    } else {
      h += `<p>${esc(t("tNone"))}. ${esc(t("tTrue"))}: ${tv.answers_hidden ? `<span class="t-badge">${esc(t("hiddenUntilEnd"))}</span>` : "$" + esc(tv.true_answer) + "$"}</p>`;
    }
    if (tv.warnings && tv.warnings.length) h += `<p class="note">${tv.warnings.map(esc).join("<br>")}</p>`;
    const sLabels = t("statLabels") || {};
    h += `<h2>${esc(t("tStats"))}</h2><div class="stat-grid">${Object.entries(tv.stats).map(([k, v]) => `<div class="stat-card"><span class="stat-k">${esc(sLabels[k] || k)}</span><span class="stat-v">${esc(v === null ? "–" : v)}</span></div>`).join("")}</div>`;
    h += `<h2>${esc(t("tLog"))}</h2><div class="strat-log">${tv.strategy_log.length ? tv.strategy_log.map((st) => `<span class="strat-step">${esc(st)}</span>`).join('<span class="strat-arr" aria-hidden="true">→</span>') : "—"}</div>`;
    box.innerHTML = h;
    typeset(box);
  }

  async function send(ev) {
    if (!state.session || state.busy) return;
    state.busy = true;
    const chat = $("#chat");
    const typing = document.createElement("div"); typing.className = "typing-wrap"; typing.innerHTML = '<span class="typing"><i></i><i></i><i></i></span>';
    chat.appendChild(typing); chat.scrollTop = chat.scrollHeight;
    document.querySelectorAll("#composer button, #composer input").forEach((el) => { el.disabled = true; });
    try {
      const s = await api(`/api/sessions/${state.session.id}/events`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.assign({ lang: state.lang }, ev)) });
      state.session = s;
      render();
    } catch (ex) {
      typing.remove();
      const p = document.createElement("p"); p.className = "form-error"; p.textContent = ex.message; chat.appendChild(p);
    } finally {
      state.busy = false;
      document.querySelectorAll("#composer button, #composer input").forEach((el) => { el.disabled = false; });
      const input = $("#answer-input"); if (!$("#answer-form").hidden) input.focus();
    }
  }

  // ---------------------------------------------------------------- wiring --
  function wire() {
    document.querySelectorAll(".lang button").forEach((b) => b.addEventListener("click", () => {
      state.lang = b.dataset.lang; localStorage.setItem("margin-lang", state.lang); applyI18n();
    }));
    const drop = $("#drop"), input = $("#file-input");
    drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
    input.addEventListener("change", () => setFiles(input.files));
    ["dragenter", "dragover"].forEach((n) => drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.add("dragging"); }));
    ["dragleave", "drop"].forEach((n) => drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.remove("dragging"); }));
    drop.addEventListener("drop", (e) => setFiles(e.dataTransfer.files));
    $("#upload-form").addEventListener("submit", readPhotos);
    $("#type-btn").addEventListener("click", () => { state.source = "typed"; openReview(null); });
    $("#add-line").addEventListener("click", () => addEditLine({ text: "" }));
    $("#diagnose-btn").addEventListener("click", diagnose);
    $("#back-home").addEventListener("click", () => show("home"));
    $("#new-problem").addEventListener("click", () => { state.session = null; setFiles([]); show("home"); });
    $("#edit-work").addEventListener("click", () => {
      const s = state.session;
      if (state.demoId) state.source = "typed";
      openReview({ question_math: s.question, task: s.teacher.mode === "solve" ? "solve" : "simplify", lines: s.lines.map((l) => ({ text: l.text, confidence: 1, crossed_out: !!l.crossed_out })) });
    });
    $("#teacher-toggle").addEventListener("click", (e) => {
      state.teacherOpen = !state.teacherOpen; e.currentTarget.setAttribute("aria-expanded", String(state.teacherOpen));
      e.currentTarget.textContent = state.teacherOpen ? t("hideTeacher") : t("teacherView"); renderTeacher();
    });
    $("#answer-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const inp = $("#answer-input"), text = inp.value.trim();
      if (!text) return;
      inp.value = ""; $("#answer-preview").innerHTML = "";
      send({ type: e.currentTarget.dataset.kind || "line", text });
    });
    livePreview($("#answer-input"), $("#answer-preview"));
    document.querySelectorAll("#helpers [data-event]").forEach((b) => b.addEventListener("click", () => send({ type: b.dataset.event })));
    $("#script-next").addEventListener("click", () => {
      const next = state.script[state.scriptIndex]; if (!next) return;
      state.scriptIndex++;
      const ev = { type: next.type };
      if (next.text) ev.text = next.text;
      if (typeof next.option === "number") ev.option = next.option;
      send(ev);
    });
    $("#practice-btn").addEventListener("click", () => {
      if (state.session) startPractice({ session_id: state.session.id }, "tutor");
    });
    $("#practice-again-btn").addEventListener("click", () => {
      if (state.practice) startPractice({ error_type: state.practice.error_type }, state.practiceReturnView);
    });
    $("#practice-back-btn").addEventListener("click", () => {
      show(state.practiceReturnView || "home");
    });
    $("#practice-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const inp = $("#practice-input"), text = inp.value.trim();
      if (!text) return;
      inp.value = ""; $("#practice-preview").innerHTML = "";
      answerPractice({ text });
    });
    livePreview($("#practice-input"), $("#practice-preview"));
  }

  // ------------------------------------------------------------- practice --
  async function startPractice(opts, returnView) {
    if (state.busy) return;
    state.busy = true;
    state.practiceReturnView = returnView || "tutor";
    try {
      const p = await api("/api/practice", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.assign({ lang: state.lang }, opts)),
      });
      state.practice = p;
      renderPractice();
      show("practice");
      setTimeout(() => { if (!$("#practice-form").hidden) $("#practice-input").focus(); }, 60);
    } catch (ex) {
      const fb = $("#practice-feedback");
      if (fb) { fb.className = "practice-feedback is-wrong"; fb.textContent = ex.message; fb.hidden = false; }
    } finally {
      state.busy = false;
    }
  }

  async function answerPractice(payload) {
    if (!state.practice || state.busy) return;
    state.busy = true;
    document.querySelectorAll("#view-practice button, #view-practice input").forEach((el) => { el.disabled = true; });
    try {
      const p = await api(`/api/practice/${state.practice.id}/answer`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.assign({ lang: state.lang }, payload)),
      });
      state.practice = p;
      renderPractice();
    } catch (ex) {
      const fb = $("#practice-feedback");
      fb.className = "practice-feedback is-wrong"; fb.textContent = ex.message; fb.hidden = false;
    } finally {
      state.busy = false;
      document.querySelectorAll("#view-practice button, #view-practice input").forEach((el) => { el.disabled = false; });
      if (!$("#practice-form").hidden) $("#practice-input").focus();
    }
  }

  function renderPractice() {
    const p = state.practice; if (!p) return;
    $("#practice-topic").textContent = p.error_label || "";
    $("#practice-progress").textContent = t("practiceStep", { i: p.index, n: p.total });
    const fb = $("#practice-feedback");
    if (p.last_feedback && p.last_feedback.text) {
      fb.className = "practice-feedback is-" + esc(p.last_feedback.verdict || "wrong");
      fb.innerHTML = md(p.last_feedback.text);
      typeset(fb);
      fb.hidden = false;
    } else {
      fb.hidden = true;
    }
    const qBox = $("#practice-question");
    const choices = $("#practice-choices");
    const form = $("#practice-form");
    const done = $("#practice-done");
    const again = $("#practice-again-btn");
    choices.innerHTML = ""; choices.hidden = true;

    if (p.finished) {
      qBox.hidden = true;
      form.hidden = true;
      done.hidden = false;
      again.hidden = false;
      const parts = String(p.summary_text || "").split(" — ");
      $("#practice-score-title").textContent = t("practiceScoreTitle", { score: parts[0] || `${p.score}/${p.total}` });
      $("#practice-score-note").textContent = parts[1] || "";
    } else if (p.question) {
      qBox.hidden = false;
      done.hidden = true;
      again.hidden = true;
      qBox.innerHTML = md(p.question.prompt);
      typeset(qBox);
      if (p.question.kind === "choice" && p.question.options) {
        form.hidden = true;
        choices.hidden = false;
        p.question.options.forEach((o, i) => {
          const b = document.createElement("button"); b.type = "button"; b.className = "choice";
          b.innerHTML = `<span class="choice-key" aria-hidden="true">${String.fromCharCode(65 + i)}</span><span class="choice-body">${md(o)}</span>`;
          typeset(b);
          b.addEventListener("click", () => answerPractice({ option: i }));
          choices.appendChild(b);
        });
      } else {
        form.hidden = false;
      }
    }
  }

  async function init() {
    wire();
    applyI18n();
    try { const h = await api("/api/health"); state.vision = h.vision; renderVisionChip(); } catch (e) { /* offline */ }
    try { renderDemos(await api("/api/demos")); } catch (e) { $("#demo-grid").textContent = e.message; }
  }
  document.addEventListener("DOMContentLoaded", init);
})();
