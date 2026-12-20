// เริ่ม migration + Dispatcher ใน process ของเว็บ (DESIGN 6 · มี 5 service เท่านั้น)
export async function register(): Promise<void> {
  if (process.env.NEXT_RUNTIME !== 'nodejs') return;
  const { ensureMigrated } = await import('./db/migrate');
  const { startDispatcher } = await import('./dispatcher');
  const boot = async (): Promise<void> => {
    try {
      await ensureMigrated();
      await startDispatcher();
    } catch (e) {
      console.error('[instrumentation] เริ่มไม่สำเร็จ ลองใหม่ใน 2 วินาที:', (e as Error).message);
      setTimeout(() => { void boot(); }, 2000);
    }
  };
  void boot();
}
