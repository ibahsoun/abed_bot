1. Define 2 channels with their IDs (from url) (bot should have access read/write acc to his job)

2. Main Pipeline:
    A job hourly/daily for each specified country/region is specified
    --> APSScheduler is created
    --> Scheduled Summarizer Starts after init
    --> Message reader starts

3. read_channel_messages: 
    --> Read messages from channel_1 every 10 seconds 
    --> categorize them(check helper.py) returns; 
        Example: input_text --> CATEGORIZER ---> [[countries], [regions], [keywords]]
    --> save them in DB

4. Summarizer:
    1. **Read Messages**  
    - Fetch all messages from the database that have `unsummarized` status for the given `schedule_type` (hourly/daily).

    2. **Load Configuration**  
    - Load `config.yaml` to get all categories (countries and regions) and their schedule settings.

    3. **Determine Active Entities**  
    - Filter entities that are enabled and match the current `schedule_type`.

    4. **Assign Messages to Entities**  
    - For each message:  
        - Extract tags (countries + regions).  
        - Check which active entities the message belongs to.  
        - Assign the message to its entity group(s).

    5. **Handle Combination Logic**  
    - If an entity has a `combine_with` group, merge its messages into that shared group.  
    - Entities without `combine_with` remain in their own separate group.

    6. **Filter Groups by Minimum Messages**  
    - Skip any group that does not meet `min_messages_to_summarize` from the config.

    7. **Generate Summaries**  
    - For each group:  
        - Generate a summary using the specified format (`bullet_points`, `structured`, `detailed`, etc.).  
        - Add an emoji header depending on whether the entity is a country or region.

    8. **Send Summaries**  
    - Send the final summary to the target Telegram channel with a proper header (hourly/daily).

    9. **Mark Messages as Summarized**  
    - Update the database to mark processed messages as `summarized` for that `schedule_type`.
