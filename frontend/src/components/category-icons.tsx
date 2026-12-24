import type { ReactNode } from 'react';
import { BasketIcon, BoltIcon, CarIcon, ChartIcon, HeartIcon, PantryIcon, PotIcon, ReceiptIcon, RepeatIcon, ShieldIcon, SunIcon, UsersIcon } from './Icons';
import {
  BankIcon, BusIcon, ChildIcon, CoinsIcon, CurveIcon, GiftIcon, HouseIcon, NoteIcon, PercentIcon, PlayIcon, QuestionIcon, ShirtIcon, SuitcaseIcon,
  SunsetIcon, TagIcon, WalletIcon, WifiIcon,
} from './MoneyIcons';

/** The symbol of every built-in category (backend/app/services/categories.py). */
const ICONS: Record<string, ReactNode> = {
  housing: <HouseIcon />,
  energy: <BoltIcon />,
  groceries: <BasketIcon />,
  household: <PantryIcon />,
  eating_out: <PotIcon />,
  car: <CarIcon />,
  transit: <BusIcon />,
  children: <ChildIcon />,
  health: <HeartIcon />,
  clothing: <ShirtIcon />,
  leisure: <SunIcon />,
  travel: <SuitcaseIcon />,
  phone_internet: <WifiIcon />,
  media: <PlayIcon />,
  insurance: <ShieldIcon />,
  gifts: <GiftIcon />,
  taxes: <ReceiptIcon />,
  fees: <PercentIcon />,
  loan: <BankIcon />,
  cash: <NoteIcon />,
  other: <TagIcon />,
  salary: <WalletIcon />,
  benefits: <UsersIcon />,
  returns: <CurveIcon />,
  other_income: <CoinsIcon />,
  savings: <CoinsIcon />,
  investing: <ChartIcon />,
  pension: <SunsetIcon />,
  transfer: <RepeatIcon />,
};

/** Own categories share one; a question mark where none is known yet. */
export const categoryIcon = (key: string | null): ReactNode => (key === null ? <QuestionIcon /> : (ICONS[key] ?? <TagIcon />));
