// Campaign manager switcher: whose rules, strategy and campaigns the app shows.
import { Box } from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";

import { api, unwrap } from "../api/client";
import { useCM } from "../cm";
import { va } from "../theme";
import { Segmented } from "./Segmented";

export function CMPicker({ fill = false }: { fill?: boolean }) {
  const { cmId, setCmId } = useCM();
  const cms = useQuery({ queryKey: ["cms"], queryFn: async () => unwrap(await api.GET("/api/cms")) });

  // first visit: default to the first CM
  useEffect(() => {
    if (cmId === null && cms.data?.length) setCmId(cms.data[0].id);
  }, [cmId, cms.data, setCmId]);

  if (!cms.data) {
    return <Box role="status" sx={{ fontSize: 12, color: va.mute }}>{cms.isError ? "Campaign managers unavailable" : "Loading…"}</Box>;
  }
  return (
    <Segmented
      label="Campaign manager"
      fill={fill}
      options={cms.data.map((cm) => ({ value: String(cm.id), label: cm.name }))}
      value={String(cmId)}
      onChange={(id) => setCmId(Number(id))}
    />
  );
}
