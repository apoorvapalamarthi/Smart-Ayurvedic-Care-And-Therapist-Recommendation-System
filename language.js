// ── Translation dictionary ──
const translations = {
  en: {
    // Navbar / Landing
    login:                  "Login",
    register:               "Register",
    hero_title:             "Smart Ayurvedic Care & Therapist Recommendation",
    hero_sub:               "Enter your symptoms and get personalized Ayurvedic treatment recommendations.",
    get_started:            "Get Started",
    feat1:                  "Symptom-based doctor recommendation",
    feat2:                  "Therapist & therapy suggestions",
    feat3:                  "Easy appointment booking",
    feat4:                  "AI Chatbot support",
    // Dashboard
    symptom_check:          "Symptom Checker",
    symptom_label:          "Symptom",
    body_part_label:        "Body Part",
    pain_level_label:       "Pain Level",
    get_recommendation:     "Get Recommendation",
    recommendation_result:  "Recommendation Result",
    doctor_label:           "Doctor",
    therapist_label:        "Therapist",
    therapy_label:          "Therapy",
    // Appointment
    book_appointment:       "📅 Apply for Appointment",
    patient_name:           "Patient Name",
    phone_label:            "Phone Number",
    address_label:          "Address",
    pref_doctor:            "Preferred Doctor (optional)",
    pref_therapist:         "Preferred Therapist (optional)",
    pref_date:              "Preferred Date",
    pref_time:              "Preferred Time",
    submit_appointment:     "Submit Appointment",
    appointment_history:    "📋 My Appointments",
    no_appointments:        "No appointments yet.",
    date_label:             "Date",
    // Chatbot page
    chatbot_title:          "🤖 AyurBot – Ayurvedic Assistant",
    chatbot_sub:            "Ask about symptoms, therapies, or Ayurvedic treatments.",
  },

  hi: {
    login:                  "लॉगिन",
    register:               "रजिस्टर",
    hero_title:             "स्मार्ट आयुर्वेदिक देखभाल और थेरेपिस्ट अनुशंसा प्रणाली",
    hero_sub:               "अपने लक्षण दर्ज करें और व्यक्तिगत आयुर्वेदिक उपचार सुझाव प्राप्त करें।",
    get_started:            "शुरू करें",
    feat1:                  "लक्षण-आधारित डॉक्टर अनुशंसा",
    feat2:                  "थेरेपिस्ट और थेरेपी सुझाव",
    feat3:                  "आसान अपॉइंटमेंट बुकिंग",
    feat4:                  "AI चैटबॉट सहायता",
    symptom_check:          "लक्षण जाँच",
    symptom_label:          "लक्षण",
    body_part_label:        "शरीर का अंग",
    pain_level_label:       "दर्द का स्तर",
    get_recommendation:     "अनुशंसा प्राप्त करें",
    recommendation_result:  "अनुशंसा परिणाम",
    doctor_label:           "डॉक्टर",
    therapist_label:        "थेरेपिस्ट",
    therapy_label:          "थेरेपी",
    book_appointment:       "📅 अपॉइंटमेंट के लिए आवेदन करें",
    patient_name:           "रोगी का नाम",
    phone_label:            "फ़ोन नंबर",
    address_label:          "पता",
    pref_doctor:            "पसंदीदा डॉक्टर (वैकल्पिक)",
    pref_therapist:         "पसंदीदा थेरेपिस्ट (वैकल्पिक)",
    pref_date:              "पसंदीदा तारीख",
    pref_time:              "पसंदीदा समय",
    submit_appointment:     "अपॉइंटमेंट जमा करें",
    appointment_history:    "📋 मेरी अपॉइंटमेंट",
    no_appointments:        "अभी तक कोई अपॉइंटमेंट नहीं।",
    date_label:             "तारीख",
    chatbot_title:          "🤖 AyurBot – आयुर्वेदिक सहायक",
    chatbot_sub:            "लक्षण, थेरेपी या आयुर्वेदिक उपचार के बारे में पूछें।",
  },

  te: {
    login:                  "లాగిన్",
    register:               "నమోదు",
    hero_title:             "స్మార్ట్ ఆయుర్వేద సంరక్షణ & థెరపిస్ట్ సిఫార్సు వ్యవస్థ",
    hero_sub:               "మీ లక్షణాలను నమోదు చేసి వ్యక్తిగత ఆయుర్వేద చికిత్స సూచనలు పొందండి.",
    get_started:            "ప్రారంభించండి",
    feat1:                  "లక్షణ-ఆధారిత వైద్యుడి సిఫార్సు",
    feat2:                  "థెరపిస్ట్ & థెరపీ సూచనలు",
    feat3:                  "సులభమైన అపాయింట్‌మెంట్ బుకింగ్",
    feat4:                  "AI చాట్‌బాట్ మద్దతు",
    symptom_check:          "లక్షణ పరీక్ష",
    symptom_label:          "లక్షణం",
    body_part_label:        "శరీర భాగం",
    pain_level_label:       "నొప్పి స్థాయి",
    get_recommendation:     "సిఫార్సు పొందండి",
    recommendation_result:  "సిఫార్సు ఫలితం",
    doctor_label:           "వైద్యుడు",
    therapist_label:        "థెరపిస్ట్",
    therapy_label:          "థెరపీ",
    book_appointment:       "📅 అపాయింట్‌మెంట్ కోసం దరఖాస్తు చేయండి",
    patient_name:           "రోగి పేరు",
    phone_label:            "ఫోన్ నంబర్",
    address_label:          "చిరునామా",
    pref_doctor:            "ఇష్టమైన వైద్యుడు (ఐచ్ఛికం)",
    pref_therapist:         "ఇష్టమైన థెరపిస్ట్ (ఐచ్ఛికం)",
    pref_date:              "ఇష్టమైన తేదీ",
    pref_time:              "ఇష్టమైన సమయం",
    submit_appointment:     "అపాయింట్‌మెంట్ సమర్పించండి",
    appointment_history:    "📋 నా అపాయింట్‌మెంట్‌లు",
    no_appointments:        "ఇంకా అపాయింట్‌మెంట్‌లు లేవు.",
    date_label:             "తేదీ",
    chatbot_title:          "🤖 AyurBot – ఆయుర్వేద సహాయకుడు",
    chatbot_sub:            "లక్షణాలు, థెరపీలు లేదా ఆయుర్వేద చికిత్సల గురించి అడగండి.",
  }
};

// ── Apply translations to all [data-key] elements ──
function switchLang(lang) {
  const dict = translations[lang] || translations["en"];
  document.querySelectorAll("[data-key]").forEach(el => {
    const key = el.getAttribute("data-key");
    if (dict[key]) el.textContent = dict[key];
  });
  // Persist choice across page navigation
  localStorage.setItem("ayur_lang", lang);
  // Sync all language dropdowns on the page
  document.querySelectorAll("#langSwitch").forEach(sel => sel.value = lang);
}

// ── Auto-apply saved language on every page load ──
document.addEventListener("DOMContentLoaded", () => {
  const saved = localStorage.getItem("ayur_lang") || "en";
  switchLang(saved);
});
