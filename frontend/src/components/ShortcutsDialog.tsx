import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { PAGE_KEYS, SHORTCUT_GROUPS } from "@/config/shortcuts";
import { useNavItems } from "@/hooks/useNavItems";

function Keys({ keys }: { keys: string[] }) {
  return (
    <span className="flex gap-1">
      {keys.map((key) => (
        <kbd
          key={key}
          className="min-w-[1.5rem] rounded border border-border/60 px-1.5 py-0.5 text-center text-[11px] font-medium text-muted-foreground"
        >
          {key}
        </kbd>
      ))}
    </span>
  );
}

interface ShortcutsDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function ShortcutsDialog({ open, onOpenChange }: ShortcutsDialogProps) {
  const pages = useNavItems().flatMap((item) => {
    const key = PAGE_KEYS[item.href];
    return key ? [{ keys: ["G", key.toUpperCase()], label: item.label }] : [];
  });
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>Keyboard shortcuts</DialogTitle>
          <DialogDescription>Press the keys in order, one at a time.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-x-10 gap-y-5 sm:grid-cols-2">
          {[[{ heading: "Go to", items: pages }], SHORTCUT_GROUPS].map((column, i) => (
            <div key={i} className="space-y-5">
              {column.map((group) => (
                <section key={group.heading}>
                  <h3 className="mb-2 text-xs font-medium text-muted-foreground">
                    {group.heading}
                  </h3>
                  <ul className="space-y-1.5">
                    {group.items.map((item) => (
                      <li
                        key={item.label}
                        className="flex items-center justify-between gap-4 text-sm"
                      >
                        {item.label}
                        <Keys keys={item.keys} />
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}
