import React, { useEffect } from 'react';
import { RefreshCw, SlidersHorizontal, X } from 'lucide-react';
import { useCockpitStore } from '../store/useCockpitStore';

export const IndicatorPluginModal: React.FC = () => {
  const open = useCockpitStore((s) => s.pluginModalOpen);
  const pluginsCatalog = useCockpitStore((s) => s.pluginsCatalog);
  const setPluginModalOpen = useCockpitStore((s) => s.setPluginModalOpen);
  const refreshPluginsList = useCockpitStore((s) => s.refreshPluginsList);
  const togglePlugin = useCockpitStore((s) => s.togglePlugin);
  const savePluginConfig = useCockpitStore((s) => s.savePluginConfig);

  useEffect(() => {
    if (open) {
      void refreshPluginsList();
    }
  }, [open, refreshPluginsList]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
      <div className="flex max-h-[85vh] w-full max-w-2xl flex-col rounded-lg border border-slate-700 bg-[#0d1422] shadow-2xl text-xs">
        <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-bold text-slate-100">
              สล็อตอินดิเคเตอร์เสริมแบบแยกอิสระ (Modular Indicator Plugins — 10 ไทม์เฟรม)
            </h2>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void refreshPluginsList()}
              className="flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-slate-300 hover:bg-slate-800"
            >
              <RefreshCw className="h-3 w-3" />
              <span>รีเฟรชปลั๊กอิน</span>
            </button>
            <button
              type="button"
              onClick={() => setPluginModalOpen(false)}
              className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="overflow-y-auto p-4 space-y-3">
          <p className="text-[11.5px] text-slate-400">
            อินดิเคเตอร์เสริมทำงานแยกขาดจากสมองแผนที่แม่ปลา V3 100% คำนวณแบบไม่เห็นอนาคต (Zero-Lookahead)
            และสามารถโยนโฟลเดอร์ปลั๊กอินใหม่ลงใน <code className="text-cyan-300">user_plugins/</code> ได้ทันที
          </p>

          {pluginsCatalog.length === 0 ? (
            <div className="rounded border border-slate-800 bg-slate-950 p-4 text-center text-slate-400">
              กำลังโหลดรายการปลั๊กอินจากระบบหลังบ้าน...
            </div>
          ) : (
            pluginsCatalog.map((item) => {
              const { manifest, config } = item;
              return (
                <div
                  key={item.plugin_id}
                  className={`rounded-md border p-3 space-y-2.5 transition ${
                    config.enabled
                      ? 'border-cyan-500/50 bg-slate-900/90'
                      : 'border-slate-800 bg-slate-950/60'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={config.enabled}
                        onChange={(e) => void togglePlugin(item.plugin_id, e.target.checked)}
                        className="h-4 w-4 accent-cyan-400 cursor-pointer"
                      />
                      <div>
                        <div className="font-bold text-slate-100 text-[13px]">
                          {manifest.display_name_th}
                          {item.is_user_plugin && (
                            <span className="ml-2 rounded bg-purple-500/20 border border-purple-400/40 px-1.5 py-0.5 text-[10px] text-purple-200">
                              ปลั๊กอินผู้ใช้ (user_plugins)
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-slate-400">
                          ตำแหน่งแสดงผล:{' '}
                          <span className="text-cyan-300 font-medium">
                            {config.slot === 'overlay' ? 'วาดทับกราฟหลัก (Overlay)' : 'หน้าต่างย่อยด้านล่าง (Sub-Pane)'}
                          </span>
                        </div>
                      </div>
                    </div>

                    {manifest.allow_slot_switch && (
                      <select
                        value={config.slot}
                        onChange={(e) =>
                          void savePluginConfig(item.plugin_id, {
                            slot: e.target.value as 'overlay' | 'subpane',
                          })
                        }
                        className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-slate-200"
                      >
                        <option value="overlay">ทับกราฟหลัก (Overlay)</option>
                        <option value="subpane">หน้าต่างย่อย (Sub-Pane)</option>
                      </select>
                    )}
                  </div>

                  {/* พารามิเตอร์ของปลั๊กอิน */}
                  {manifest.params && manifest.params.length > 0 && (
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-1">
                      {manifest.params.map((p) => {
                        const curVal = config.params?.[p.key] ?? p.default;
                        return (
                          <div key={p.key} className="space-y-0.5">
                            <label className="block text-[10.5px] text-slate-400">{p.label_th}</label>
                            {p.type === 'select' && Array.isArray(p.options) ? (
                              <select
                                value={String(curVal)}
                                onChange={(e) =>
                                  void savePluginConfig(item.plugin_id, {
                                    params: { ...config.params, [p.key]: e.target.value },
                                  })
                                }
                                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] text-slate-100"
                              >
                                {p.options.map((opt) => (
                                  <option key={opt} value={opt}>
                                    {opt === 'CURRENT' ? 'ตามหน้าจอปัจจุบัน' : opt}
                                  </option>
                                ))}
                              </select>
                            ) : p.type === 'bool' ? (
                              <label className="flex items-center gap-1.5 pt-1 cursor-pointer">
                                <input
                                  type="checkbox"
                                  checked={Boolean(curVal)}
                                  onChange={(e) =>
                                    void savePluginConfig(item.plugin_id, {
                                      params: { ...config.params, [p.key]: e.target.checked },
                                    })
                                  }
                                  className="accent-cyan-400"
                                />
                                <span className="text-slate-200">เปิดแสดง</span>
                              </label>
                            ) : (
                              <input
                                type="number"
                                min={p.min}
                                max={p.max}
                                step={p.type === 'float' ? 0.1 : 1}
                                value={Number(curVal)}
                                onChange={(e) => {
                                  const v = p.type === 'float' ? parseFloat(e.target.value) : parseInt(e.target.value, 10);
                                  if (Number.isFinite(v)) {
                                    void savePluginConfig(item.plugin_id, {
                                      params: { ...config.params, [p.key]: v },
                                    });
                                  }
                                }}
                                className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-[11px] text-slate-100 tabular-nums"
                              />
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* ตั้งค่าสี ความหนา และการเปิด/ปิดรายเส้น (Plot Styles) */}
                  {manifest.plots && manifest.plots.length > 0 && (
                    <div className="flex flex-wrap items-center gap-3 border-t border-slate-800/80 pt-2">
                      {manifest.plots.map((pl) => {
                        const st = config.plots?.[pl.plot_id] ?? {
                          color: pl.default_color,
                          width: pl.default_width,
                          visible: pl.default_visible,
                        };
                        return (
                          <div key={pl.plot_id} className="flex items-center gap-1.5 rounded bg-slate-950/80 px-2 py-1 border border-slate-800">
                            <input
                              type="checkbox"
                              checked={st.visible}
                              onChange={(e) =>
                                void savePluginConfig(item.plugin_id, {
                                  plots: {
                                    ...config.plots,
                                    [pl.plot_id]: { ...st, visible: e.target.checked },
                                  },
                                })
                              }
                              className="accent-cyan-400"
                            />
                            <input
                              type="color"
                              value={st.color}
                              onChange={(e) =>
                                void savePluginConfig(item.plugin_id, {
                                  plots: {
                                    ...config.plots,
                                    [pl.plot_id]: { ...st, color: e.target.value },
                                  },
                                })
                              }
                              className="h-4 w-5 cursor-pointer border-0 bg-transparent p-0"
                              title={`เลือกสีเส้น ${pl.label_th}`}
                            />
                            <span className="text-[11px] text-slate-200">{pl.label_th}</span>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
};
