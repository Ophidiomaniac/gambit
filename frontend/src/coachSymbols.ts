export type InsightMarker = "pin"|"fork"|"skewer"|"castle"|"double_check"|"discovered"|"file"|"passed"|"break"|"pawns"|"outpost"|"center"|"promotion"|"checkmate"|"check"|"capture"|"development";
export const insightColors={checkmate:"#ffc548",move:"#f09a3e",sacrifice:"#16b8b8",attack:"#ed5058",defend:"#4698f1",control:"#ffffff",trade_even:"#e6c648",trade_gain:"#4cce72",trade_reply:"#ec65a5",prevent:"#f09a3e",lost_control:"#89949e",hanging:"#4698f1",threat:"#ff705b"};

export const markerPaths={
    pin:"M8 3h8l-1 6 3 3v2H6v-2l3-3z M12 14v7",
    fork:"M12 21V11 M12 15L5 8V3 M12 15l7-7V3 M12 11V3",
    skewer:"M4 12h15 M15 8l4 4-4 4 M7 7v10 M11 8v8",
    castle:"M5 21V8h14v13 M4 8V3h4v3h3V3h3v3h3V3h3v5 M9 21v-6h6v6",
    double_check:"M5 5l6 7-6 7 M13 5l6 7-6 7",
    discovered:"M3 18l14-14 M11 4h6v6 M5 7l4 4",
    file:"M7 3v18 M12 3v18 M17 3v18",
    passed:"M12 21V4 M6 10l6-6 6 6",
    break:"M4 18l7-7 M11 11V5 M11 11h6 M15 19l5-5",
    pawns:"M8 4v16 M16 4v16 M5 8h6 M13 8h6",
    outpost:"M12 3l3 6 6 3-6 3-3 6-3-6-6-3 6-3z",
    center:"M5 5h14v14H5z M12 8v8 M8 12h8",
    promotion:"M4 18l2-9 5 4 3-8 4 8 3-4-2 9z M5 21h14",
    checkmate:"M4 18l2-9 5 4 3-8 4 8 3-4-2 9z M5 21h14",
    check:"M5 12l5 5L20 6",
    capture:"M4 12h15 M14 7l5 5-5 5 M5 6v12",
    development:"M5 19L19 5 M12 5h7v7"
  } as const;
