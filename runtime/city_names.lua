local framework = OpenApoc.Framework
if framework.Config.getString("Framework.Language") == "ru_RU.UTF-8" then
    local state = OpenApoc.GameState
    local difficulty = state.difficulty
    if difficulty >= 0 and difficulty <= 4 then
        if not state:appendGameState("openapoc_ru/city" .. tostring(difficulty)) then
            framework.LogError("OpenApoc RU failed to load city names for difficulty " .. tostring(difficulty))
        end
    end
end
