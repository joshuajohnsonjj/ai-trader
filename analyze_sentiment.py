import openai
import tweepy

from config import OPENAI_API_KEY, TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET

openai.api_key = OPENAI_API_KEY

def fetch_tweets(keyword, count=10):
    """Fetch recent tweets containing a keyword."""
    auth = tweepy.OAuth1UserHandler(TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET)
    api = tweepy.API(auth)
    tweets = api.search_tweets(q=keyword, count=count, lang="en")
    return [tweet.text for tweet in tweets]

def analyze_sentiment(texts):
    """Analyze sentiment using OpenAI."""
    prompt = "Classify the sentiment (positive, neutral, or negative) of these tweets:\n\n"
    for idx, text in enumerate(texts):
        prompt += f"{idx+1}. {text}\n"
    
    prompt += "\nReturn a JSON object with the sentiment breakdown."
    
    response = openai.Completion.create(
        engine="text-davinci-003",
        prompt=prompt,
        max_tokens=150
    )
    return response['choices'][0]['text']
