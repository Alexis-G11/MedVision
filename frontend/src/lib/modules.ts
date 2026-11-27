import { Bone, Brain, Microscope, LucideIcon } from 'lucide-react';
import { ModuleKey } from './types';

export interface ModuleMeta {
  key: ModuleKey;
  title: string;
  short: string;
  path: string;
  icon: LucideIcon;
}

/** Display metadata. Stage and deployment come from the API (GET /api/modules). */
export const MODULES: Record<ModuleKey, ModuleMeta> = {
  malaria: { key: 'malaria', title: 'Malaria Detection', short: 'Malaria', path: '/modules/malaria', icon: Microscope },
  fracture: { key: 'fracture', title: 'Bone Fracture Detection', short: 'Bone fracture', path: '/modules/fracture', icon: Bone },
  'brain-tumor': { key: 'brain-tumor', title: 'Brain Tumor Classification', short: 'Brain tumor', path: '/modules/brain-tumor', icon: Brain },
};

export const MODULE_ORDER: ModuleKey[] = ['malaria', 'fracture', 'brain-tumor'];

export function moduleTitle(key: string): string {
  return MODULES[key as ModuleKey]?.title ?? key;
}

/** Tone for a predicted label: positive findings use eosin, negative findings use the viable green. */
export function labelTone(label: string | null | undefined): 'positive' | 'negative' | 'neutral' {
  if (!label) return 'neutral';
  const l = label.toLowerCase();
  if (/(uninfected|not\s*fractured|no\s*tumou?r|negative|normal)/.test(l)) return 'negative';
  if (/(parasitized|infected|fractured|glioma|meningioma|pituitary|positive)/.test(l)) return 'positive';
  return 'neutral';
}
