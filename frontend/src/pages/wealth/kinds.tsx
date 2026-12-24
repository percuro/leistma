import type { ReactNode } from 'react';
import { ChartIcon } from '../../components/Icons';
import { BankIcon, CardIcon, CoinsIcon, HouseIcon, PercentIcon, WalletIcon } from '../../components/MoneyIcons';
import type { AccountKind } from '../../lib/types';

export const KINDS: AccountKind[] = ['giro', 'savings', 'credit_card', 'cash', 'depot', 'loan', 'asset'];

const ICONS: Record<AccountKind, ReactNode> = {
  giro: <BankIcon />, savings: <CoinsIcon />, credit_card: <CardIcon />, cash: <WalletIcon />, depot: <ChartIcon />, loan: <PercentIcon />, asset: <HouseIcon />,
};

export const kindIcon = (kind: AccountKind) => ICONS[kind];

export const hasBank = (kind: AccountKind) => kind !== 'cash' && kind !== 'asset';
export const hasIban = (kind: AccountKind) => kind === 'giro' || kind === 'savings';
