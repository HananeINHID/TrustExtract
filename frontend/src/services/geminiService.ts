
import {
  getGenerativeModel,
  type GenerativeModel,
} from "firebase/ai";
import { getFirebaseAI } from "../config/firebase";

let cachedModel: GenerativeModel | undefined;

function getGeminiModel(): GenerativeModel {
  if (!cachedModel) {
    cachedModel = getGenerativeModel(getFirebaseAI(), {
      model: "gemini-3.8-flash",
      systemInstruction:
        "Tu es un assistant spécialisé dans la confidentialité et la protection des données. Réponds clairement en français. Ne demande jamais à l'utilisateur de partager des documents contenant des informations personnelles ou sensibles.",
    });
  }

  return cachedModel;
}

export async function askGemini(question: string): Promise<string> {
  const cleanQuestion = question.trim();

  if (!cleanQuestion) {
    throw new Error("La question ne peut pas être vide.");
  }

  const model = getGeminiModel();
  const result = await model.generateContent(cleanQuestion);

  return result.response.text();
}
