{ pkgs, ... }: {
  home.packages = [ pkgs.unstable.maccy ];

  targets.darwin.defaults."org.p0deje.Maccy" = {
    enabledPasteboardTypes = [
      "public.file-url"
      "public.png"
      "public.tiff"
      "public.jpeg"
      "public.heic"
      "public.html"
      "public.rtf"
      "public.utf8-plain-text"
    ];
    historySize = 200;
    sortBy = "lastCopiedAt";
  };
}
