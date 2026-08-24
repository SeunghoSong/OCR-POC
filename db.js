import 'dotenv/config';
import { createClient } from '@supabase/supabase-js';
import OpenAI from 'openai';

const supabase = createClient(process.env.SUPABASE_URL, process.env.SUPABASE_SERVICE_KEY);
const openai = new OpenAI({ apiKey: process.env.OPENAI_API_KEY });

export async function insertOcrRecord(payload, seq) {
  const { card_id, card_body, timestamp } = payload;

  const embeddingRes = await openai.embeddings.create({
    model: 'text-embedding-3-small',
    input: card_body,
  });
  const embedding = embeddingRes.data[0].embedding;

  const { data, error } = await supabase
    .from('ocr_records')
    .insert({ card_id, seq, card_body, embedding, captured_at: timestamp });

  if (error) {
    console.error('Insert 실패:', error);
    throw error;
  }
  return data;
}