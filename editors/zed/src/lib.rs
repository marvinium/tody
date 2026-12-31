use zed_extension_api::{self as zed, settings::LspSettings, LanguageServerId, Result};

struct TodyExtension;

impl zed::Extension for TodyExtension {
    fn new() -> Self {
        TodyExtension
    }

    fn language_server_command(
        &mut self,
        _id: &LanguageServerId,
        worktree: &zed::Worktree,
    ) -> Result<zed::Command> {
        let configured = LspSettings::for_worktree("tody", worktree)
            .ok()
            .and_then(|s| s.binary)
            .and_then(|b| b.path);
        let command = configured
            .or_else(|| worktree.which("tody"))
            .ok_or("tody not found on PATH; set lsp.tody.binary.path in Zed settings")?;
        Ok(zed::Command {
            command,
            args: vec!["lsp".into()],
            env: worktree.shell_env(),
        })
    }
}

zed::register_extension!(TodyExtension);
