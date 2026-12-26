// ── Rule-based response dictionary ──
const responses = {
  // Symptoms from dataset
  "back pain":        "🌿 Kati Basti therapy helps relieve lower back pain. Recommended doctor: Ayurvedic Spine Specialist.",
  "hand fracture":    "🌿 Abhyanga Oil Massage aids bone healing. Recommended doctor: Ayurvedic Bone Specialist.",
  "stress":           "🌿 Shirodhara therapy calms the nervous system and reduces stress. Try Ashwagandha supplements.",
  "knee pain":        "🌿 Janu Basti therapy relieves knee pain and stiffness. Recommended doctor: Ayurvedic Orthopedic Specialist.",
  "headache":         "🌿 Shirodhara therapy and Pathyadi Kadha help relieve chronic headaches.",
  "skin rash":        "🌿 Lepam therapy with neem paste helps treat skin rashes. Recommended doctor: Ayurvedic Dermatologist.",
  "digestive issues": "🌿 Virechana (Panchakarma) therapy cleanses the digestive system. Try Triphala churna.",
  "joint pain":       "🌿 Abhyanga Oil Massage with Mahanarayana Taila relieves joint pain effectively.",
  "anxiety":          "🌿 Shirodhara therapy and Brahmi supplements help reduce anxiety and calm the mind.",
  "neck pain":        "🌿 Greeva Basti therapy relieves neck stiffness and cervical pain.",

  // Therapy queries
  "abhyanga":         "💆 Abhyanga is a full-body warm oil massage that improves circulation and relieves muscle pain.",
  "panchakarma":      "💆 Panchakarma is a 5-step detox therapy that cleanses the body of toxins over 7–21 days.",
  "shirodhara":       "💆 Shirodhara involves pouring warm oil on the forehead to calm the mind and treat stress.",
  "kati basti":       "💆 Kati Basti is a lower back therapy using warm medicated oil retained in a dough ring.",
  "janu basti":       "💆 Janu Basti is a knee therapy using warm oil to reduce pain and improve mobility.",
  "greeva basti":     "💆 Greeva Basti is a neck therapy that relieves cervical spondylosis and neck stiffness.",
  "lepam":            "💆 Lepam is a herbal paste application therapy used for skin conditions and joint swelling.",
  "virechana":        "💆 Virechana is a Panchakarma purgation therapy that cleanses the liver and digestive tract.",

  // General queries
  "appointment":      "📅 You can book an appointment from your User Dashboard. Click 'Apply for Appointment'.",
  "doctor":           "🩺 Our doctors include specialists in Bone, Spine, Mental Wellness, Orthopedics, and more.",
  "therapist":        "💆 Our therapists specialize in Abhyanga, Shirodhara, Kati Basti, Panchakarma, and more.",
  "ayurveda":         "🌿 Ayurveda is a 5000-year-old Indian system of natural healing using herbs, diet, and therapies.",
  "hello":            "👋 Hello! I am AyurBot. Ask me about any symptom or Ayurvedic therapy.",
  "hi":               "👋 Hi there! How can I help you today?",
  "help":             "ℹ️ You can ask me about: symptoms, therapies (Abhyanga, Shirodhara, etc.), doctors, or appointments.",
};

// ── Match user input against response keys ──
function getResponse(input) {
  const text = input.toLowerCase().trim();
  // Exact or partial key match
  for (const key in responses) {
    if (text.includes(key)) return responses[key];
  }
  return "🤔 I'm not sure about that. Please consult an Ayurvedic doctor or try asking about a specific symptom like 'back pain' or 'stress'.";
}

// ── Append a message bubble to the chat container ──
function appendMsg(sender, text) {
  // Works for both the floating widget (#chatbot-messages) and the full page (.chatbot-messages-full)
  const container = document.getElementById("chatbot-messages") ||
                    document.querySelector(".chatbot-messages-full");
  if (!container) return;
  const div = document.createElement("div");
  div.className = sender === "user" ? "msg-user" : "msg-bot";
  div.textContent = text;
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
}

// ── Send message handler ──
function sendMsg() {
  const input = document.getElementById("chatInput");
  const text = input.value.trim();
  if (!text) return;
  appendMsg("user", text);
  input.value = "";
  // Small delay so the user message renders first
  setTimeout(() => appendMsg("bot", getResponse(text)), 300);
}

// ── Toggle floating chatbot widget (used in user_dashboard) ──
function toggleChat() {
  const box = document.getElementById("chatbot-box");
  if (!box) return;
  const isHidden = box.style.display === "none" || box.style.display === "";
  box.style.display = isHidden ? "flex" : "none";
  box.style.flexDirection = "column";
  if (isHidden) document.getElementById("chatInput").focus();
}
