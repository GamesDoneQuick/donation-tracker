export {};

declare global {
  interface Date {
    format(mask?: string, utc?: boolean): string;
  }

  interface JQueryCollection {
    each(callback: (this: HTMLElement) => void): JQueryCollection;
    html(): string;
    html(htmlString: string): JQueryCollection;
  }

  interface JQueryStatic {
    (selector: string | HTMLElement): JQueryCollection;
    (ready: () => void): void;
  }

  interface Window {
    $: JQueryStatic;
    jQuery: JQueryStatic;
    django: {
      jQuery: JQueryStatic;
    };
    AdminApp: any;
    TrackerApp: any;
  }
}
