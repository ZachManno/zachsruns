'use client';

import { createContext, useContext } from 'react';
import { Skin } from '@/lib/skin';

const SkinContext = createContext<Skin>('default');

export function SkinProvider({ skin, children }: { skin: Skin; children: React.ReactNode }) {
  return <SkinContext.Provider value={skin}>{children}</SkinContext.Provider>;
}

export function useSkin(): Skin {
  return useContext(SkinContext);
}
