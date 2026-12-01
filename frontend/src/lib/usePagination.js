import { useState, useMemo, useEffect } from "react";

export function usePagination(items = [], initialPageSize = 10) {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(initialPageSize);

  const totalItems = items.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));

  useEffect(() => {
    if (page > totalPages) {
      setPage(1);
    }
  }, [page, totalPages]);

  const currentPage = page > totalPages ? 1 : page;
  const pagedItems = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return items.slice(start, start + pageSize);
  }, [items, currentPage, pageSize]);

  function changePageSize(value) {
    setPageSize(value);
    setPage(1);
  }

  return {
    page: currentPage,
    setPage,
    pageSize,
    setPageSize: changePageSize,
    totalItems,
    totalPages,
    pagedItems,
  };
}
