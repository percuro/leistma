import { SlidersIcon } from '../../components/Icons';
import { TagIcon } from '../../components/MoneyIcons';
import { SettingGroup, SettingRow } from '../../components/SettingRow';
import { useCategories, useRules } from '../../hooks/useMoney';
import { useT } from '../../i18n';

/** What sorts the bookings: the categories and the rules. */
export function SortingRows({ show }: { show: (sheet: string) => void }) {
  const t = useT();
  const { categories } = useCategories();
  const rules = useRules();
  return (
    <SettingGroup title={t.bookings.sorting}>
      <SettingRow icon={<TagIcon />} title={t.categories.title} onOpen={() => show('categories')}
        value={t.categories.ownCount(categories.all.filter((category) => category.name !== null && !category.archived).length)} />
      <SettingRow icon={<SlidersIcon />} title={t.rules.title} onOpen={() => show('rules')} value={rules.data && t.rules.count(rules.data.length)} />
    </SettingGroup>
  );
}
