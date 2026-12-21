import { Pagination } from 'antd';

/** 卡片列表的分頁：只有一頁時不顯示；換頁時捲回頂端 */
export function ListPager({
  page,
  pageSize,
  total,
  onChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onChange: (page: number) => void;
}) {
  if (total <= pageSize) return null;
  return (
    <Pagination
      align="center"
      style={{ marginTop: 16 }}
      current={page}
      pageSize={pageSize}
      total={total}
      showSizeChanger={false}
      onChange={(next) => {
        onChange(next);
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }}
    />
  );
}
