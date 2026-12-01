using System.Text.Json;

namespace AgenticForge.Domain.Contracts;

/// <summary>Checks one assertion keyword of a schema (Strategy): its value must be one the subset supports.</summary>
internal delegate void KeywordCheck(string where, string keyword, JsonElement value);
