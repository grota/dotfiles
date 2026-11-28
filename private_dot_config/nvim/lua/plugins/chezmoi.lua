-- Replaces the LazyVim util.chezmoi extra.
-- Edits chezmoi source files natively, applies on save, and transparently
-- decrypts/re-encrypts encrypted_* (*.asc, *.age) files via chezmoi decrypt/encrypt.
return {
  {
    "dpezto/chezmoi-template.nvim",
    lazy = false,
    version = "*",
    init = function()
      -- Workaround for a chezmoi-template.nvim bug: it detects a decrypted buffer's
      -- filetype inside BufReadPost, after Neovim already set one from the
      -- .asc/.age extension (e.g. "ascendc"). Content-based detection (shebangs)
      -- refuses to run once a filetype was set in the same event, and targets
      -- ignored via .chezmoiignore get no detection at all. Re-detect once the
      -- read has finished, from the deployed name and the decrypted content.
      vim.api.nvim_create_autocmd("BufReadPost", {
        group = vim.api.nvim_create_augroup("chezmoi_decrypted_ft", { clear = true }),
        pattern = { "*.asc", "*.age" },
        callback = function(ev)
          vim.schedule(function()
            local buf = ev.buf
            if not vim.api.nvim_buf_is_valid(buf) or not vim.b[buf].chezmoi_decrypted then
              return
            end
            if vim.b[buf].chezmoi_target_ft then
              return -- the plugin already resolved it
            end
            local resolve = require("chezmoi-template.resolve")
            local target = resolve.target_path(ev.file) or resolve.resolve_path(ev.file)
            local ft, on_detect = vim.filetype.match({ filename = target, buf = buf })
            if on_detect then
              on_detect(buf)
            end
            -- No match (e.g. ssh private keys): plain buffer, not the .asc highlighter
            vim.bo[buf].filetype = ft or ""
            resolve.seed(buf, ft)
          end)
        end,
      })
    end,
    ---@module 'chezmoi-template'
    ---@type chezmoi-template.Config
    opts = {
      encryption = { enabled = true },
      keymaps = { enabled = true },
    },
    keys = {
      { "<leader>sz", "<cmd>Chezmoi pick<cr>", desc = "Chezmoi" },
    },
  },
}
